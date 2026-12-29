"""Khoảng nghỉ riêng và ẩn slide khỏi video (PR-PIPE-17)."""

import copy
import io
import json
from collections.abc import AsyncGenerator, Callable
from typing import Any
from uuid import UUID

import httpx
import pytest
from pptx import Presentation
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.database import get_db
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import deck_editing, runs
from app.domains.lectures.models import Lecture, LectureJob, LectureStatus
from app.domains.lectures.schemas import RenderOptions, SlideInput
from app.domains.lectures.source import narration_source_hash, video_input_hash
from app.domains.lectures.video_update import slides_without_fresh_narration
from app.main import app
from app.media import (
    FFmpegVideoAssembler,
    RemotionClient,
    SlideDeckSpec,
    SlideSpec,
    TTSService,
)
from app.media.pptx_exporter import PPTXExporter
from app.media.tts import Speech
from app.workers import common
from app.workers.runs import slide_rewrite as rewrite_worker
from app.workers.runs import video as video_worker
from tests.conftest import auth_headers

Sessions = async_sessionmaker[AsyncSession]
VOICE = {"voice": "vi-female-1", "speech_rate": 1.0}
# Hash cố định của bộ 2 slide ("Một", "Hai") trước khi thêm hai trường mới.
LEGACY_VIDEO_HASH = "34c8af013203d7741e066c3e84ba412baebf82c53a444486bfb1fb3ffa87b2c0"


@pytest.fixture(autouse=True)
def fake_services(monkeypatch: pytest.MonkeyPatch) -> None:
    """Thay cho Redis và renderer."""

    class Pool:
        async def enqueue_job(self, *_args: Any, **_options: Any) -> None: ...

    async def get_pool() -> Pool:
        return Pool()

    async def publish(*_args: Any) -> None: ...

    async def render(self: RemotionClient, deck: SlideDeckSpec, render_options: dict) -> bytes:
        return b"mp4"

    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    monkeypatch.setattr(runs, "publish_lecture_event", publish)
    monkeypatch.setattr(common, "publish_lecture_event", publish)
    monkeypatch.setattr(RemotionClient, "render_video", render)


@pytest.fixture
def sessions(monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions) -> Sessions:
    monkeypatch.setattr(common, "AsyncSessionLocal", real_sessions)
    monkeypatch.setattr(video_worker, "AsyncSessionLocal", real_sessions)
    monkeypatch.setattr(rewrite_worker, "AsyncSessionLocal", real_sessions)
    return real_sessions


@pytest.fixture
async def api(sessions: Sessions, committed_user: User) -> AsyncGenerator[httpx.AsyncClient, None]:
    """API dùng phiên DB thật, giống test_video_run.py."""

    async def real_db() -> AsyncGenerator[AsyncSession, None]:
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = real_db
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test/api/v1/lectures",
        headers=auth_headers(committed_user),
    ) as http:
        yield http
    app.dependency_overrides.pop(get_db)


def _deck(*scripts: str, overrides: dict[int, dict[str, Any]] | None = None) -> SlideDeckSpec:
    slides = []
    for i, script in enumerate(scripts, start=1):
        item: dict[str, Any] = {
            "slide_id": f"s{i}",
            "slide_number": i,
            "title": f"Ý {i}",
            "narration_script": script,
        }
        if overrides and i in overrides:
            item.update(overrides[i])
        slides.append(item)
    deck = SlideDeckSpec.model_validate({"deck_title": "Quang hợp", "slides": slides})
    for slide in deck.slides:
        if slide.narration_script:
            slide.narration_source_hash = narration_source_hash(slide)
    return deck


async def _lecture(
    sessions: Sessions, user: User, deck: SlideDeckSpec | dict[str, Any]
) -> Lecture:
    deck_json = deck.model_dump(mode="json") if isinstance(deck, SlideDeckSpec) else deck
    lecture = Lecture(
        user_id=user.id,
        title="Quang hợp",
        deck_json=deck_json,
        status=LectureStatus.SLIDES_READY,
    )
    async with sessions() as db:
        db.add(lecture)
        await db.commit()
    return lecture


async def _detail(api: httpx.AsyncClient, lecture: Lecture) -> dict:
    response = await api.get(f"/{lecture.id}")
    assert response.status_code == 200, response.text
    return response.json()


async def _estimate(api: httpx.AsyncClient, lecture: Lecture, **params: Any) -> dict:
    response = await api.get(f"/{lecture.id}/estimate", params=params)
    assert response.status_code == 200, response.text
    return response.json()


async def _save(api: httpx.AsyncClient, lecture: Lecture, change: Callable[[list], Any]) -> dict:
    detail = await _detail(api, lecture)
    slides = [
        {name: slide[name] for name in SlideInput.model_fields if name in slide}
        for slide in detail["deck"]["slides"]
    ]
    change(slides)
    body = {
        "content_version": detail["content_version"],
        "deck_title": detail["deck"]["deck_title"],
        "slides": slides,
    }
    response = await api.patch(f"/{lecture.id}/deck", json=body)
    assert response.status_code == 200, response.text
    return response.json()


async def _build(api: httpx.AsyncClient, lecture: Lecture, **options: Any) -> dict:
    response = await api.post(f"/{lecture.id}/videos", json=VOICE | options)
    assert response.status_code == 202, response.text
    job = response.json()["job"]
    assert await video_worker.run_video({}, job["id"]) == "completed"
    return job


async def _amounts(sessions: Sessions, user: User) -> list[int]:
    async with sessions() as db:
        rows = await db.scalars(
            select(CreditTransaction.amount)
            .where(CreditTransaction.user_id == user.id)
            .order_by(CreditTransaction.created_at)
        )
        return list(rows.all())


# --- Schema, giá trị biên và dữ liệu cũ ---


def test_slide_spec_defaults_old_json_and_bounds():
    old_slide = SlideSpec.model_validate({"slide_number": 1, "title": "Slide cũ"})
    assert old_slide.pause_after_sec is None
    assert old_slide.hidden_from_video is False

    for valid in (None, 0.0, 0.6, 2.5, 5.0):
        slide = SlideSpec(slide_number=1, title="OK", pause_after_sec=valid)
        assert slide.pause_after_sec == valid
        inp = SlideInput(title="OK", pause_after_sec=valid)
        assert inp.pause_after_sec == valid

    for bad in (-0.1, 5.1, float("nan"), float("inf")):
        with pytest.raises(ValidationError):
            SlideSpec(slide_number=1, title="Sai", pause_after_sec=bad)
        with pytest.raises(ValidationError):
            SlideInput(title="Sai", pause_after_sec=bad)


def test_llm_json_schema_hides_scene_settings():
    schema_text = json.dumps(SlideDeckSpec.model_json_schema())
    assert "pause_after_sec" not in schema_text
    assert "hidden_from_video" not in schema_text


# --- Lưu slide và giữ trường khi client cũ không gửi ---


async def test_save_deck_persists_keeps_when_omitted_and_not_teacher_edited(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    before = await _detail(api, lecture)
    before_hash = before["deck"]["slides"][0]["narration_source_hash"]

    # Đặt khoảng nghỉ riêng và ẩn slide: không tính là teacher_edited, không đổi narration_source_hash.
    saved = await _save(
        api,
        lecture,
        lambda slides: (
            slides[0].update(pause_after_sec=2.5),
            slides[1].update(hidden_from_video=True, pause_after_sec=0.0),
        ),
    )
    s1, s2 = saved["deck"]["slides"]
    assert (s1["pause_after_sec"], s1["hidden_from_video"], s1["teacher_edited"]) == (
        2.5,
        False,
        False,
    )
    assert (s2["pause_after_sec"], s2["hidden_from_video"], s2["teacher_edited"]) == (
        0.0,
        True,
        False,
    )
    assert s1["narration_source_hash"] == before_hash
    assert saved["stale_narration_slide_ids"] == []

    # Client cũ không gửi hai trường này: máy chủ giữ nguyên giá trị đang có.
    def drop_new_fields(slides: list) -> None:
        for slide in slides:
            slide.pop("pause_after_sec", None)
            slide.pop("hidden_from_video", None)
        slides.append({"slide_id": None, "title": "Slide mới"})

    kept = await _save(api, lecture, drop_new_fields)
    k1, k2, k3 = kept["deck"]["slides"]
    assert (k1["pause_after_sec"], k1["hidden_from_video"]) == (2.5, False)
    assert (k2["pause_after_sec"], k2["hidden_from_video"]) == (0.0, True)
    assert (k3["pause_after_sec"], k3["hidden_from_video"]) == (None, False)

    # Gửi tường minh pause_after_sec=None thì đưa về mặc định None.
    reset = await _save(api, lecture, lambda slides: slides[0].update(pause_after_sec=None))
    assert reset["deck"]["slides"][0]["pause_after_sec"] is None
    assert reset["deck"]["slides"][1]["hidden_from_video"] is True


@pytest.mark.parametrize("bad_pause", [-0.1, 5.1])
async def test_save_deck_rejects_out_of_range_pause(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User, bad_pause: float
):
    lecture = await _lecture(sessions, committed_user, _deck("Một"))
    detail = await _detail(api, lecture)
    slides = [
        {name: slide[name] for name in SlideInput.model_fields if name in slide}
        for slide in detail["deck"]["slides"]
    ]
    slides[0]["pause_after_sec"] = bad_pause

    response = await api.patch(
        f"/{lecture.id}/deck",
        json={
            "content_version": detail["content_version"],
            "deck_title": detail["deck"]["deck_title"],
            "slides": slides,
        },
    )
    assert response.status_code == 422


# --- AI soạn lại một slide không làm mất hai giá trị ---


async def test_slide_rewrite_keeps_pause_and_hidden_from_video(
    sessions: Sessions, committed_user: User
):
    deck = _deck(
        "Một",
        "Hai",
        overrides={2: {"pause_after_sec": 3.2, "hidden_from_video": True}},
    )
    lecture = await _lecture(sessions, committed_user, deck)
    async with sessions() as db:
        job = await deck_editing.request_rewrite(db, lecture, "s2")

    assert await rewrite_worker.run_slide_rewrite({}, str(job.id)) == "completed"

    async with sessions() as db:
        refreshed = await db.get_one(Lecture, lecture.id)
    rewritten = refreshed.deck_json["slides"][1]
    assert rewritten["pause_after_sec"] == 3.2
    assert rewritten["hidden_from_video"] is True


async def test_restoring_a_slide_keeps_current_scene_settings(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    deck = _deck("Một", "Hai", overrides={2: {"pause_after_sec": 3.2, "hidden_from_video": True}})
    # Bản trước được cất khi slide chưa ẩn và chưa chỉnh khoảng nghỉ.
    deck.slides[1].previous_slide = _deck("Một", "Lời cũ").slides[1].model_dump(
        mode="json", exclude={"previous_slide"}
    )
    lecture = await _lecture(sessions, committed_user, deck)

    async with sessions() as db:
        restored = await deck_editing.restore_slide(db, lecture.id, "s2")

    slide = restored.deck_json["slides"][1]
    assert slide["narration_script"] == "Lời cũ"
    assert (slide["pause_after_sec"], slide["hidden_from_video"]) == (3.2, True)


# --- Dấu vết video_input_hash và narration_source_hash ---


def test_video_input_hash_backward_compatible_and_detects_changes():
    options = RenderOptions()
    base_deck = _deck("Một", "Hai")
    assert video_input_hash(base_deck, options, "vi") == LEGACY_VIDEO_HASH

    # Đặt đúng giá trị mặc định (0.6 và False) vẫn cho dấu vết giống hệt bài cũ.
    explicit_default = _deck(
        "Một",
        "Hai",
        overrides={1: {"pause_after_sec": 0.6, "hidden_from_video": False}},
    )
    assert video_input_hash(explicit_default, options, "vi") == LEGACY_VIDEO_HASH

    # pause_after_sec = 0.0 (falsy) và giá trị khác 0.6 đều phải làm đổi hash.
    zero_pause = _deck("Một", "Hai", overrides={1: {"pause_after_sec": 0.0}})
    long_pause = _deck("Một", "Hai", overrides={1: {"pause_after_sec": 2.0}})
    hidden_second = _deck("Một", "Hai", overrides={2: {"hidden_from_video": True}})
    assert video_input_hash(zero_pause, options, "vi") != LEGACY_VIDEO_HASH
    assert video_input_hash(long_pause, options, "vi") != LEGACY_VIDEO_HASH
    assert video_input_hash(hidden_second, options, "vi") != LEGACY_VIDEO_HASH
    assert video_input_hash(zero_pause, options, "vi") != video_input_hash(
        long_pause, options, "vi"
    )

    # Sửa chữ hoặc lời đọc của slide đang ẩn không làm đổi video_input_hash.
    edited_hidden = _deck(
        "Một",
        "Lời mới trên slide ẩn",
        overrides={2: {"hidden_from_video": True, "title": "Tiêu đề mới"}},
    )
    assert video_input_hash(edited_hidden, options, "vi") == video_input_hash(
        hidden_second, options, "vi"
    )

    # narration_source_hash không phụ thuộc pause_after_sec hay hidden_from_video.
    plain = base_deck.slides[0]
    modified = plain.model_copy(update={"pause_after_sec": 4.0, "hidden_from_video": True})
    assert narration_source_hash(modified) == narration_source_hash(plain)


# --- Slide ẩn trong dựng video, mục lục, TTS, trình chiếu và PowerPoint ---


async def test_hidden_slide_skipped_in_video_but_kept_in_detail_and_pptx(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    # Slide 2 bị ẩn và thiếu lời đọc; slide 3 bị ẩn và có lời đọc cũ kèm ký hiệu.
    deck = _deck(
        "Lời đọc một",
        "",
        r"Lời cũ \frac{1}{2}",
        "Lời đọc bốn",
        overrides={
            2: {"hidden_from_video": True},
            3: {"hidden_from_video": True},
        },
    )
    # Làm slide 3 bị cũ lời đọc để chứng minh slide ẩn không chặn dựng video.
    deck.slides[2].title = "Đã đổi tiêu đề"
    assert slides_without_fresh_narration(deck) == []

    # PowerPoint vẫn giữ đủ cả 4 slide.
    pptx_doc = Presentation(io.BytesIO(PPTXExporter().export(deck)))
    assert len(pptx_doc.slides) == 4

    lecture = await _lecture(sessions, committed_user, deck)
    detail = await _detail(api, lecture)
    assert [s["slide_id"] for s in detail["deck"]["slides"]] == ["s1", "s2", "s3", "s4"]
    assert detail["missing_narration_slide_ids"] == []
    assert detail["stale_narration_slide_ids"] == []
    assert detail["symbol_narration_slide_ids"] == []

    spoken_texts: list[str] = []
    rendered_slide_ids: list[str] = []
    rendered_numbers: list[int] = []
    wav = TTSService._build_mock_wav(duration_sec=3.0)

    async def fake_tts(self: TTSService, *, text: str, **_options: Any) -> Speech:
        spoken_texts.append(text)
        return Speech(wav, "wav", None)

    async def capture_render(
        self: RemotionClient, render_deck: SlideDeckSpec, render_options: dict
    ) -> bytes:
        rendered_slide_ids.extend(s.slide_id for s in render_deck.slides)
        rendered_numbers.extend(s.slide_number for s in render_deck.slides)
        return b"mp4"

    monkeypatch.setattr(TTSService, "synthesize", fake_tts)
    monkeypatch.setattr(RemotionClient, "render_video", capture_render)

    job = await _build(api, lecture)

    assert spoken_texts == ["Lời đọc một", "Lời đọc bốn"]
    assert rendered_slide_ids == ["s1", "s4"]
    # Khung hình ghi "Slide 2 / 2", không phải "Slide 4 / 2".
    assert rendered_numbers == [1, 2]
    assert [s["slide_number"] for s in (await _detail(api, lecture))["deck"]["slides"]] == [1, 2, 3, 4]
    async with sessions() as db:
        done = await db.get_one(LectureJob, UUID(job["id"]))
    assert [c["title"] for c in done.video_chapters] == ["Ý 1", "Ý 4"]


async def test_hidden_slide_skipped_in_ffmpeg_fallback(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    deck = _deck(
        "Một",
        "",
        "Ba",
        overrides={
            1: {"pause_after_sec": 1.4},
            2: {"hidden_from_video": True},
            3: {"pause_after_sec": 0.0},
        },
    )
    lecture = await _lecture(sessions, committed_user, deck)
    wav = TTSService._build_mock_wav(duration_sec=3.0)
    captured_durations: list[float] = []

    async def fake_tts(self: TTSService, *, text: str, **_options: Any) -> Speech:
        return Speech(wav, "wav", None)

    async def fake_assemble(self: FFmpegVideoAssembler, segments: list) -> bytes:
        captured_durations.extend(duration for *_rest, duration in segments)
        return b"mp4"

    monkeypatch.setattr(settings, "RENDERER_ENGINE", "ffmpeg")
    monkeypatch.setattr(TTSService, "synthesize", fake_tts)
    monkeypatch.setattr(FFmpegVideoAssembler, "assemble", fake_assemble)

    await _build(api, lecture)

    assert captured_durations == [4.4, 3.0]


async def test_pause_after_sec_and_2s_floor_drive_durations_and_chapters(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    deck = _deck(
        "Ngắn không nghỉ",
        "Vừa mặc định",
        "Vừa nghỉ dài",
        "Ngắn có nghỉ",
        overrides={
            1: {"pause_after_sec": 0.0},
            2: {"pause_after_sec": None},
            3: {"pause_after_sec": 2.5},
            4: {"pause_after_sec": 1.5},
        },
    )
    lecture = await _lecture(sessions, committed_user, deck)
    durations_by_text = {
        "Ngắn không nghỉ": 1.2,  # 1.2 + 0.0 -> kẹp sàn 2.0
        "Vừa mặc định": 3.0,  # 3.0 + 0.6 -> 3.6
        "Vừa nghỉ dài": 3.0,  # 3.0 + 2.5 -> 5.5
        "Ngắn có nghỉ": 1.0,  # 1.0 + 1.5 -> 2.5
    }
    rendered_durations: list[float] = []

    async def fake_tts(self: TTSService, *, text: str, **_options: Any) -> Speech:
        return Speech(TTSService._build_mock_wav(duration_sec=durations_by_text[text]), "wav", None)

    async def capture_render(
        self: RemotionClient, render_deck: SlideDeckSpec, render_options: dict
    ) -> bytes:
        rendered_durations.extend(s.estimated_duration_sec for s in render_deck.slides)
        return b"mp4"

    monkeypatch.setattr(TTSService, "synthesize", fake_tts)
    monkeypatch.setattr(RemotionClient, "render_video", capture_render)

    job = await _build(api, lecture)

    assert rendered_durations == [2.0, 3.6, 5.5, 2.5]
    async with sessions() as db:
        done = await db.get_one(LectureJob, UUID(job["id"]))
    assert done.video_chapters == [
        {"title": "Ý 1", "start_sec": 0.0},
        {"title": "Ý 2", "start_sec": 2.0},
        {"title": "Ý 3", "start_sec": 5.6},
        {"title": "Ý 4", "start_sec": 11.1},
    ]


# --- Ẩn hết slide thì từ chối trước khi trừ credit ---


async def test_all_slides_hidden_refuses_video_before_charging_credits(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    deck = _deck(
        "Một",
        "Hai",
        overrides={1: {"hidden_from_video": True}, 2: {"hidden_from_video": True}},
    )
    lecture = await _lecture(sessions, committed_user, deck)

    response = await api.post(f"/{lecture.id}/videos", json=VOICE)

    assert response.status_code == 409, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "not_ready"
    assert detail["message"] and any(word in detail["message"].lower() for word in ("ẩn", "slide"))
    assert await _amounts(sessions, committed_user) == []
    async with sessions() as db:
        jobs = (await db.scalars(select(LectureJob).where(LectureJob.lecture_id == lecture.id))).all()
    assert jobs == []


# --- Phí cập nhật video và cảnh báo video cũ ---


async def test_pause_change_or_hiding_costs_2_credits_without_revoicing(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai", "Ba"))
    await _build(api, lecture)

    # Đếm mọi lần gọi TTS sau video đầu tiên.
    tts_calls: list[str] = []
    original_tts = TTSService.synthesize

    async def spy_tts(self: TTSService, *, text: str, **options: Any) -> Speech:
        tts_calls.append(text)
        return await original_tts(self, text=text, **options)

    monkeypatch.setattr(TTSService, "synthesize", spy_tts)

    # 1. Chỉ đổi khoảng nghỉ: báo video cũ, phí 2 credit, không đọc lại giọng.
    await _save(api, lecture, lambda slides: slides[0].update(pause_after_sec=2.0))
    assert (await _detail(api, lecture))["video_outdated"] is True
    estimate = await _estimate(api, lecture)
    assert estimate["video_cost"] == 2
    assert estimate["video_update"]["revoice_slide_ids"] == []
    assert (await _build(api, lecture))["credit_cost"] == 2
    assert tts_calls == []
    assert (await _detail(api, lecture))["video_outdated"] is False

    # 2. Ẩn một slide: báo video cũ, phí 2 credit, không đọc lại giọng.
    await _save(api, lecture, lambda slides: slides[1].update(hidden_from_video=True))
    assert (await _detail(api, lecture))["video_outdated"] is True
    estimate = await _estimate(api, lecture)
    assert estimate["video_cost"] == 2
    assert estimate["video_update"]["revoice_slide_ids"] == []
    assert (await _build(api, lecture))["credit_cost"] == 2
    assert tts_calls == []
    assert (await _detail(api, lecture))["video_outdated"] is False

    # 3. Đưa khoảng nghỉ về mặc định 0.6 rồi sang None: sau khi dựng 0.6, đổi thành None không báo cũ.
    await _save(api, lecture, lambda slides: slides[0].update(pause_after_sec=0.6))
    assert (await _detail(api, lecture))["video_outdated"] is True
    await _build(api, lecture)
    await _save(api, lecture, lambda slides: slides[0].update(pause_after_sec=None))
    assert (await _detail(api, lecture))["video_outdated"] is False


async def test_unhiding_slide_charges_1_credit_when_not_voiced_in_latest_video(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    await _build(api, lecture)

    # Ẩn rồi hiện lại trước khi dựng video mới: video gần nhất vẫn có giọng s2 -> không tính thêm.
    await _save(api, lecture, lambda slides: slides[1].update(hidden_from_video=True))
    await _save(api, lecture, lambda slides: slides[1].update(hidden_from_video=False))
    assert (await _detail(api, lecture))["video_outdated"] is False
    estimate = await _estimate(api, lecture)
    assert (estimate["video_cost"], estimate["video_update"]["revoice_slide_ids"]) == (2, [])

    # Ẩn s2 và dựng video mới (chỉ còn s1), rồi cho hiện lại s2 -> tính 2 + 1 = 3 credit.
    await _save(api, lecture, lambda slides: slides[1].update(hidden_from_video=True))
    assert (await _build(api, lecture))["credit_cost"] == 2
    await _save(api, lecture, lambda slides: slides[1].update(hidden_from_video=False))

    assert (await _detail(api, lecture))["video_outdated"] is True
    estimate = await _estimate(api, lecture)
    assert (estimate["video_cost"], estimate["video_update"]["revoice_slide_ids"]) == (3, ["s2"])
    assert (await _build(api, lecture))["credit_cost"] == 3
    assert await _amounts(sessions, committed_user) == [-15, -2, -3]


async def test_old_lecture_and_video_without_new_fields_are_not_outdated(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    """Bài và video lưu từ bản cũ (không có pause_after_sec, hidden_from_video) không bị báo cũ."""
    deck = _deck("Một", "Hai")
    lecture = await _lecture(sessions, committed_user, deck)
    job = await _build(api, lecture)

    # Xóa hẳn hai khóa mới khỏi JSON trong DB để giả lập dữ liệu trước PR-PIPE-17.
    async with sessions() as db:
        row_lecture = await db.get_one(Lecture, lecture.id)
        row_job = await db.get_one(LectureJob, UUID(job["id"]))
        old_deck = copy.deepcopy(row_lecture.deck_json)
        old_snapshot = copy.deepcopy(row_job.deck_snapshot)
        for container in (old_deck, old_snapshot):
            for slide in container["slides"]:
                slide.pop("pause_after_sec", None)
                slide.pop("hidden_from_video", None)
        row_lecture.deck_json = old_deck
        row_job.deck_snapshot = old_snapshot
        row_job.input_hash = LEGACY_VIDEO_HASH
        await db.commit()

    detail = await _detail(api, lecture)
    assert detail["video_outdated"] is False
    estimate = await _estimate(api, lecture)
    assert (estimate["video_cost"], estimate["video_update"]["revoice_slide_ids"]) == (2, [])
