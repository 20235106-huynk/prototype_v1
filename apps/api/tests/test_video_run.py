"""Phí cập nhật video, video cũ và dừng lúc đang dựng (PR-FLOW-07)."""

import asyncio
import io
import subprocess
from collections.abc import AsyncGenerator, Callable
from typing import Any, get_args
from uuid import UUID

import httpx
import pytest
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.database import get_db
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import runs
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
)
from app.domains.lectures.schemas import RenderOptions, SlideInput
from app.domains.lectures.source import narration_source_hash, video_input_hash
from app.main import app
from app.media import (
    FFmpegVideoAssembler,
    RemotionClient,
    SlideDeckSpec,
    TTSService,
    remotion_client,
)
from app.media.slide_spec import BackgroundMotif
from app.media.tts import Speech, audio_duration_sec
from app.workers import common
from app.workers.runs import video as video_worker
from tests.conftest import auth_headers, needs_ffmpeg

Sessions = async_sessionmaker[AsyncSession]
VOICE = {"voice": "vi-female-1", "speech_rate": 1.0}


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
    return real_sessions


@pytest.fixture
async def api(sessions: Sessions, committed_user: User) -> AsyncGenerator[httpx.AsyncClient, None]:
    """API với phiên DB thật, để các yêu cầu đồng thời khóa dòng của nhau."""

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


def _deck(*scripts: str) -> SlideDeckSpec:
    slides = [
        {"slide_id": f"s{i}", "slide_number": i, "title": f"Ý {i}", "narration_script": script}
        for i, script in enumerate(scripts, start=1)
    ]
    deck = SlideDeckSpec.model_validate({"deck_title": "Quang hợp", "slides": slides})
    for slide in deck.slides:
        slide.narration_source_hash = narration_source_hash(slide)
    return deck


async def _lecture(sessions: Sessions, user: User, deck: SlideDeckSpec) -> Lecture:
    lecture = Lecture(
        user_id=user.id,
        title="Quang hợp",
        deck_json=deck.model_dump(mode="json"),
        status=LectureStatus.SLIDES_READY,
    )
    async with sessions() as db:
        db.add(lecture)
        await db.commit()
    return lecture


async def _build(api: httpx.AsyncClient, lecture: Lecture, **options: Any) -> dict:
    """Bấm dựng video và chạy worker tới khi xong. Trả lần chạy lúc vừa tạo."""
    response = await api.post(f"/{lecture.id}/videos", json=VOICE | options)
    assert response.status_code == 202, response.text
    job = response.json()["job"]
    assert await video_worker.run_video({}, job["id"]) == "completed"
    return job


async def _estimate(api: httpx.AsyncClient, lecture: Lecture, **params: Any) -> dict:
    response = await api.get(f"/{lecture.id}/estimate", params=params)
    assert response.status_code == 200, response.text
    return response.json()


async def _detail(api: httpx.AsyncClient, lecture: Lecture) -> dict:
    return (await api.get(f"/{lecture.id}")).json()


async def _save(api: httpx.AsyncClient, lecture: Lecture, change: Callable[[list], Any]) -> dict:
    """Sửa danh sách slide như web rồi lưu."""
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


async def _amounts(sessions: Sessions, user: User) -> list[int]:
    async with sessions() as db:
        rows = await db.scalars(
            select(CreditTransaction.amount)
            .where(CreditTransaction.user_id == user.id)
            .order_by(CreditTransaction.created_at)
        )
        return list(rows.all())


# --- Video cũ ---


def _changed(**fields: Any) -> SlideDeckSpec:
    deck = _deck("Một", "Hai")
    deck.slides[0] = deck.slides[0].model_copy(update=fields)
    return deck


def test_input_hash_covers_only_what_viewers_see_and_hear():
    options = RenderOptions()
    base = video_input_hash(_deck("Một", "Hai"), options, "vi")

    for same in (
        _changed(speaker_notes="Nhắc học sinh ghi bài"),
        _changed(teacher_reviewed=True, grounding_status="grounded"),
        _changed(image_hint="Lá cây", audio_hash="x", estimated_duration_sec=20),
    ):
        assert video_input_hash(same, options, "vi") == base

    reordered = _deck("Một", "Hai")
    reordered.slides.reverse()
    recolored = _deck("Một", "Hai")
    recolored.theme.primary_color = "#000000"
    for different in (
        _changed(title="Khác"),
        _changed(bullets=["Ý mới"]),
        _changed(narration_script="Lời khác"),
        _changed(image_key="a.png"),
        reordered,
        recolored,
    ):
        assert video_input_hash(different, options, "vi") != base

    slower = RenderOptions.model_validate({"video": {"speech_rate": 0.9}})
    assert video_input_hash(_deck("Một", "Hai"), slower, "vi") != base


def test_background_motif_makes_the_video_old_only_when_drawn():
    options = RenderOptions()
    deck = _deck("Một", "Hai")
    # Hash của bộ slide này trước khi có họa tiết: video đã làm không được bị báo là đã cũ.
    before_motifs = "34c8af013203d7741e066c3e84ba412baebf82c53a444486bfb1fb3ffa87b2c0"
    assert video_input_hash(deck, options, "vi") == before_motifs

    hashes = {
        video_input_hash(deck.model_copy(update={"background_motif": motif}), options, "vi")
        for motif in get_args(BackgroundMotif)
    }
    assert before_motifs in hashes
    assert len(hashes) == 5


async def test_video_is_outdated_only_after_a_visible_change(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    assert (await _detail(api, lecture))["video_outdated"] is False  # chưa có video
    await _build(api, lecture, voice="vi-male-1")
    assert (await _detail(api, lecture))["video_outdated"] is False

    saved = await _save(api, lecture, lambda slides: slides[0].update(speaker_notes="Ghi chú"))
    assert saved["video_outdated"] is False

    saved = await _save(api, lecture, lambda slides: slides[0].update(narration_script="Mới"))
    assert saved["video_outdated"] is True


async def test_edit_while_building_makes_the_new_video_outdated(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    job = (await api.post(f"/{lecture.id}/videos", json=VOICE)).json()["job"]
    await _save(api, lecture, lambda slides: slides.reverse())

    assert await video_worker.run_video({}, job["id"]) == "completed"

    assert (await _detail(api, lecture))["video_outdated"] is True


async def test_narration_with_symbols_is_reported(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", r"Ta có \frac{1}{2}", "A → B"))
    assert (await _detail(api, lecture))["symbol_narration_slide_ids"] == ["s2", "s3"]


# --- Phí ---


async def test_first_video_costs_the_full_price(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    estimate = await _estimate(api, lecture)
    assert (estimate["video_cost"], estimate["video_update"]) == (15, None)
    assert (await _build(api, lecture))["credit_cost"] == 15


def _reorder(slides: list) -> None:
    slides.reverse()


def _delete(slides: list) -> None:
    slides.pop()


def _change_nothing(slides: list) -> None:
    """Không đổi gì: dựng lại vẫn thu phần cố định."""


def _edit_notes(slides: list) -> None:
    slides[0]["speaker_notes"] = "Ghi chú"


def _edit_script(slides: list) -> None:
    slides[1]["narration_script"] = "Hai mới"


def _edit_text_but_keep_script(slides: list) -> None:
    slides[0] |= {"title": "Đổi", "narration_confirmed": True}


def _add_slide(slides: list) -> None:
    slides.append({"title": "Thêm", "narration_script": "Bốn"})


@pytest.mark.parametrize(
    ("change", "revoiced"),
    [
        (_change_nothing, 0),
        (_reorder, 0),
        (_delete, 0),
        (_edit_notes, 0),
        (_edit_text_but_keep_script, 0),
        (_edit_script, 1),
        (_add_slide, 1),
    ],
)
async def test_update_charges_what_the_estimate_said(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    change: Callable[[list], None],
    revoiced: int,
):
    """Từng dòng trong bảng "Cập nhật video khi slide đã đổi" của spec/11."""
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai", "Ba"))
    await _build(api, lecture)
    await _save(api, lecture, change)

    estimate = await _estimate(api, lecture)
    job = await _build(api, lecture)

    assert len(estimate["video_update"]["revoice_slide_ids"]) == revoiced
    assert estimate["video_cost"] == estimate["video_update"]["cost"] == 2 + revoiced
    assert job["credit_cost"] == estimate["video_cost"]
    assert await _amounts(sessions, committed_user) == [-15, -2 - revoiced]


async def test_new_voice_revoices_everything_up_to_the_cap(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck(*"abc"))
    long_lecture = await _lecture(sessions, committed_user, _deck(*"abcdefghijklmnopq"))
    async with sessions() as db:
        (await db.get_one(User, committed_user.id)).credit_balance = 100
        await db.commit()
    for item, cost in ((lecture, 5), (long_lecture, 15)):
        await _build(api, item)
        # Không gửi giọng thì tính theo giọng của video vừa dựng.
        assert (await _estimate(api, item))["video_cost"] == 2
        for option in ({"voice": "vi-male-1"}, {"speech_rate": 1.2}):
            assert (await _estimate(api, item, **option))["video_cost"] == cost
        assert (await _build(api, item, voice="vi-male-1"))["credit_cost"] == cost


async def test_preview_does_not_change_the_price(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    await _build(api, lecture)
    await _save(api, lecture, _edit_script)
    heard = await api.post(f"/{lecture.id}/narration/preview", json={"slide_id": "s2"} | VOICE)
    assert heard.status_code == 200, heard.text

    assert (await _estimate(api, lecture))["video_update"]["revoice_slide_ids"] == ["s2"]


async def test_plan_lists_slides_that_need_new_narration(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    await _build(api, lecture)
    await _save(api, lecture, lambda slides: slides[0].update(title="Đổi"))

    plan = (await _estimate(api, lecture))["video_update"]
    assert (plan["rewrite_slide_ids"], plan["revoice_slide_ids"]) == (["s1"], [])
    refused = await api.post(f"/{lecture.id}/videos", json=VOICE)
    assert refused.json()["detail"]["slide_ids"] == ["s1"]


async def test_two_updates_at_once_charge_the_estimate_once(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    await _build(api, lecture)
    await _save(api, lecture, _edit_script)
    cost = (await _estimate(api, lecture))["video_cost"]
    body = VOICE | {"expected_cost": cost}

    responses = await asyncio.gather(
        *(api.post(f"/{lecture.id}/videos", json=body) for _ in range(2))
    )

    assert sorted(r.status_code for r in responses) == [202, 409]
    assert await _amounts(sessions, committed_user) == [-15, -cost]


@pytest.mark.parametrize("saved_before_pricing", [True, False])
async def test_saving_at_the_same_time_never_splits_price_and_snapshot(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
    saved_before_pricing: bool,
):
    """Lưu slide chen vào giữa lúc bấm dựng: phí luôn là phí của đúng bản slide được chụp."""
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    await _build(api, lecture)
    original = runs.plan_video_update

    async def plan(*args: Any) -> Any:
        # Bản trước khi lưu giá 2, bản sau khi lưu giá 3, nên lấy lệch bản là thấy ngay.
        if saved_before_pricing:
            await _save(api, lecture, _edit_script)
        result = await original(*args)
        if not saved_before_pricing:
            await _save(api, lecture, _edit_script)
        return result

    monkeypatch.setattr(runs, "plan_video_update", plan)
    response = await api.post(f"/{lecture.id}/videos", json=VOICE)

    assert response.status_code == 202, response.text
    async with sessions() as db:
        job = await db.get_one(LectureJob, UUID(response.json()["job"]["id"]))
        saved = await db.get_one(Lecture, lecture.id)
    assert saved.deck_json["slides"][1]["narration_script"] == "Hai mới"
    changed = job.deck_snapshot["slides"][1]["narration_script"] == "Hai mới"
    assert job.credit_cost == 2 + changed


async def test_changed_price_is_refused_without_charging(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    await _build(api, lecture)
    cost = (await _estimate(api, lecture))["video_cost"]
    await _save(api, lecture, _edit_script)  # ở tab khác

    refused = await api.post(f"/{lecture.id}/videos", json=VOICE | {"expected_cost": cost})

    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "cost_changed")
    assert await _amounts(sessions, committed_user) == [-15]


async def test_failed_update_keeps_the_old_video_and_refunds(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    await _build(api, lecture)
    latest = (await _detail(api, lecture))["latest_video"]
    before = latest["job_id"]
    assert [chapter["title"] for chapter in latest["chapters"]] == ["Ý 1", "Ý 2"]
    assert latest["chapters"][0]["start_sec"] == 0
    await _save(api, lecture, _edit_script)

    async def broken(self: TTSService, **_options: Any) -> tuple[bytes, str]:
        raise RuntimeError("TTS is down")

    monkeypatch.setattr(TTSService, "synthesize", broken)
    with pytest.raises(RuntimeError, match="TTS is down"):
        await _build(api, lecture)

    # URL có hạn được ký lại mỗi lần đọc nên chỉ so mã lần chạy.
    assert (await _detail(api, lecture))["latest_video"]["job_id"] == before
    assert await _amounts(sessions, committed_user) == [-15, -3, 3]
    # So với video thành công gần nhất, không phải lần vừa lỗi.
    assert (await _estimate(api, lecture))["video_cost"] == 3


# --- Dừng lúc đang ở renderer ---


@pytest.mark.parametrize(
    ("was_waiting", "voiced", "refunded"),
    [(True, False, True), (True, True, False), (False, False, False), (None, False, False)],
)
async def test_cancel_at_the_renderer(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
    was_waiting: bool | None,
    voiced: bool,
    refunded: bool,
):
    """Chỉ hoàn khi video còn xếp hàng và chưa đọc giọng mới. None: renderer không trả lời."""
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    await _build(api, lecture)
    if voiced:
        await _save(api, lecture, _edit_script)
    cancelled: list[str] = []
    stops: list[httpx.Response] = []

    async def cancel(self: RemotionClient) -> bool:
        cancelled.append(self._render_id)
        if was_waiting is None:
            raise httpx.ConnectError("renderer is down")
        return was_waiting

    async def render(self: RemotionClient, deck: SlideDeckSpec, render_options: dict) -> bytes:
        # Giáo viên bấm Dừng khi video đang ở renderer, rồi renderer báo lỗi cho worker.
        stops.append(await api.post(f"/{lecture.id}/runs/{self._render_id}/cancel"))
        raise httpx.HTTPError("409 Render cancelled")

    async def never(self: FFmpegVideoAssembler, segments: list) -> bytes:
        raise AssertionError("Dựng bằng FFmpeg sau khi đã dừng")

    monkeypatch.setattr(RemotionClient, "cancel", cancel)
    monkeypatch.setattr(RemotionClient, "render_video", render)
    monkeypatch.setattr(FFmpegVideoAssembler, "assemble", never)
    job = (await api.post(f"/{lecture.id}/videos", json=VOICE)).json()["job"]

    assert await video_worker.run_video({}, job["id"]) == "stopped"

    assert cancelled == [job["id"]]
    cost = 3 if voiced else 2
    [stopped] = [response.json() for response in stops]
    assert (stopped["status"], stopped["refunded_credits"]) == ("cancelled", cost * refunded)
    assert await _amounts(sessions, committed_user) == [-15, -cost] + [cost] * refunded


async def test_cancel_before_the_renderer_does_not_call_it(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    async def cancel(self: RemotionClient) -> bool:
        raise AssertionError("Video chưa tới renderer")

    monkeypatch.setattr(RemotionClient, "cancel", cancel)
    lecture = await _lecture(sessions, committed_user, _deck("Một"))
    job = (await api.post(f"/{lecture.id}/videos", json=VOICE)).json()["job"]
    async with sessions() as db:
        run = await db.get_one(LectureJob, UUID(job["id"]))
        run.status = LectureJobStatus.SYNTHESIZING_AUDIO
        await db.commit()

    assert (await api.post(f"/{lecture.id}/runs/{job['id']}/cancel")).status_code == 200
    assert await _amounts(sessions, committed_user) == [-15]


async def _start_at_renderer(api: httpx.AsyncClient, sessions: Sessions, lecture: Lecture) -> UUID:
    """Tạo lần chạy video đang ở renderer và chưa đọc giọng mới."""
    response = await api.post(f"/{lecture.id}/videos", json=VOICE)
    job_id = UUID(response.json()["job"]["id"])
    async with sessions() as db:
        (await db.get_one(LectureJob, job_id)).status = LectureJobStatus.ASSEMBLING_VIDEO
        await db.commit()
    return job_id


async def test_two_stops_at_once_keep_the_refund(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    """Lần đầu bỏ được video đang chờ; lần hai gặp 404 nhưng lại đặt cancelled trước."""
    asked, second_done = asyncio.Event(), asyncio.Event()

    async def cancel(self: RemotionClient) -> bool:
        if asked.is_set():
            return False
        asked.set()
        await second_done.wait()
        return True

    monkeypatch.setattr(RemotionClient, "cancel", cancel)
    lecture = await _lecture(sessions, committed_user, _deck("Một"))
    url = f"/{lecture.id}/runs/{await _start_at_renderer(api, sessions, lecture)}/cancel"

    # TaskGroup: test đỏ thì hủy luôn lần đầu, để nó không giữ khóa làm bước dọn dẹp chờ mãi.
    async with asyncio.timeout(20), asyncio.TaskGroup() as group:
        first = group.create_task(api.post(url))
        await asked.wait()
        second = await api.post(url)
        assert await _amounts(sessions, committed_user) == [-15]
        second_done.set()

    assert [r.json()["status"] for r in (first.result(), second)] == ["cancelled", "cancelled"]
    assert await _amounts(sessions, committed_user) == [-15, 15]
    assert (await api.post(url)).json()["status"] == "cancelled"
    assert await _amounts(sessions, committed_user) == [-15, 15]


@pytest.mark.parametrize(
    ("already_refunded", "voiced", "refunds"),
    [(False, False, [15]), (True, False, [15]), (False, True, [])],
)
async def test_lecture_deleted_while_the_renderer_is_asked(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
    already_refunded: bool,
    voiced: bool,
    refunds: list[int],
):
    """Lần chạy bị dừng ở tab khác rồi bài bị xóa: video còn chờ thì vẫn hoàn đúng một lần."""
    lecture = await _lecture(sessions, committed_user, _deck("Một"))
    job_id = await _start_at_renderer(api, sessions, lecture)
    if voiced:
        await video_worker._mark_voiced(job_id)

    async def cancel(self: RemotionClient) -> bool:
        async with sessions() as db:
            if already_refunded:
                await runs.refund_failed_run(db, job_id=job_id, reason="Lỗi")
            else:
                (await db.get_one(LectureJob, job_id)).status = LectureJobStatus.CANCELLED
                await db.commit()
        assert (await api.delete(f"/{lecture.id}")).status_code == 204
        return True

    monkeypatch.setattr(RemotionClient, "cancel", cancel)
    async with asyncio.timeout(20):
        stopped = await api.post(f"/{lecture.id}/runs/{job_id}/cancel")

    assert stopped.status_code == 404
    assert await _amounts(sessions, committed_user) == [-15, *refunds]
    async with sessions() as db:
        user = await db.get_one(User, committed_user.id)
        assert user.credit_balance == 15 + sum(refunds)


@pytest.mark.parametrize(
    ("change", "status", "refunds"),
    [("completed", "completed", []), ("failed", "failed", [15]), ("voiced", "cancelled", [])],
)
async def test_run_changes_while_the_renderer_is_asked(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
    status: str,
    refunds: list[int],
):
    """Renderer nói "còn chờ", nhưng lần chạy vừa xong, vừa lỗi hoặc vừa đọc giọng mới."""
    lecture = await _lecture(sessions, committed_user, _deck("Một"))
    job_id = await _start_at_renderer(api, sessions, lecture)

    async def nothing(*_args: Any) -> None: ...

    async def cancel(self: RemotionClient) -> bool:
        if change == "completed":
            await common.finish_run(job_id, nothing)
        elif change == "failed":
            async with sessions() as db:
                await runs.refund_failed_run(db, job_id=job_id, reason="Lỗi")
        else:
            await video_worker._mark_voiced(job_id)
        return True

    monkeypatch.setattr(RemotionClient, "cancel", cancel)
    async with asyncio.timeout(20):
        stopped = await api.post(f"/{lecture.id}/runs/{job_id}/cancel")

    assert stopped.json()["status"] == status
    assert await _amounts(sessions, committed_user) == [-15, *refunds]


async def test_stop_before_the_first_new_voice_skips_tts(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    """Bấm Dừng ngay trước lượt đọc đầu tiên: không gọi TTS dù chưa tới nhịp heartbeat."""
    lecture = await _lecture(sessions, committed_user, _deck("Một"))
    job_id = (await api.post(f"/{lecture.id}/videos", json=VOICE)).json()["job"]["id"]
    voice_slide = video_worker.voice_slide

    async def not_rendering(self: RemotionClient) -> bool:
        return False

    async def stop_then_voice(*args: Any, **options: Any) -> Any:
        stopped = await api.post(f"/{lecture.id}/runs/{job_id}/cancel")
        assert stopped.json()["status"] == "cancelled"
        return await voice_slide(*args, **options)

    async def never(self: TTSService, **_options: Any) -> tuple[bytes, str]:
        raise AssertionError("Gọi TTS sau khi đã dừng")

    monkeypatch.setattr(RemotionClient, "cancel", not_rendering)
    monkeypatch.setattr(video_worker, "voice_slide", stop_then_voice)
    monkeypatch.setattr(TTSService, "synthesize", never)

    assert await video_worker.run_video({}, job_id) == "stopped"


@pytest.mark.parametrize("fallback_fails", [False, True])
async def test_fallback_started_before_the_stop_is_saved(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
    fallback_fails: bool,
):
    """Renderer bỏ video, worker kịp chuyển sang FFmpeg rồi lần chạy mới được đặt cancelled."""
    lecture = await _lecture(sessions, committed_user, _deck("Một", "Hai"))
    await _build(api, lecture)
    at_renderer, dropped, fallback_started, stopped = (asyncio.Event() for _ in range(4))

    async def render(self: RemotionClient, deck: SlideDeckSpec, render_options: dict) -> bytes:
        at_renderer.set()
        await dropped.wait()
        raise httpx.HTTPError("409 Render cancelled")

    async def cancel(self: RemotionClient) -> bool:
        dropped.set()
        await fallback_started.wait()
        return True

    async def assemble(self: FFmpegVideoAssembler, segments: list) -> bytes:
        fallback_started.set()
        await stopped.wait()
        if fallback_fails:
            raise RuntimeError("FFmpeg failed")
        return b"mp4"

    monkeypatch.setattr(RemotionClient, "render_video", render)
    monkeypatch.setattr(RemotionClient, "cancel", cancel)
    monkeypatch.setattr(FFmpegVideoAssembler, "assemble", assemble)
    monkeypatch.setattr(
        video_worker, "render_slide_pngs", lambda deck, *_args, **_options: [b"png"] * 2
    )
    job = (await api.post(f"/{lecture.id}/videos", json=VOICE)).json()["job"]

    async with asyncio.timeout(20):
        worker = asyncio.create_task(video_worker.run_video({}, job["id"]))
        await at_renderer.wait()
        response = await api.post(f"/{lecture.id}/runs/{job['id']}/cancel")
        stopped.set()
        [result] = await asyncio.gather(worker, return_exceptions=True)

    assert response.json()["status"] == "cancelled"
    assert isinstance(result, RuntimeError) if fallback_fails else result == "skipped"
    async with sessions() as db:
        run = await db.get_one(LectureJob, UUID(job["id"]))
    assert (run.status, run.video_key) == (LectureJobStatus.CANCELLED, None)
    assert await _amounts(sessions, committed_user) == [-15, -2, 2]


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [(200, {"was_waiting": True}, True), (200, {"was_waiting": False}, False), (404, {}, False)],
)
async def test_remotion_client_cancel(
    monkeypatch: pytest.MonkeyPatch, status: int, body: dict, expected: bool
):
    requests: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(status, json=body)

    original = httpx.AsyncClient
    monkeypatch.setattr(
        remotion_client.httpx,
        "AsyncClient",
        lambda **options: original(transport=httpx.MockTransport(answer), **options),
    )

    assert await RemotionClient("run-1").cancel() is expected
    [request] = requests
    assert (request.method, request.url.path) == ("DELETE", "/renders/run-1")
    assert request.headers["authorization"] == f"Bearer {settings.REMOTION_API_TOKEN}"


async def test_remotion_client_cancel_has_one_overall_deadline(monkeypatch: pytest.MonkeyPatch):
    async def never_answer(_request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(30)
        return httpx.Response(200, json={"was_waiting": True})

    original = httpx.AsyncClient
    monkeypatch.setattr(remotion_client, "CANCEL_TIMEOUT_SEC", 0.05)
    monkeypatch.setattr(
        remotion_client.httpx,
        "AsyncClient",
        lambda **options: original(transport=httpx.MockTransport(never_answer), **options),
    )

    async with asyncio.timeout(5):
        with pytest.raises(TimeoutError):
            await RemotionClient("run-1").cancel()


# --- Độ dài lời đọc ---


async def test_streamed_wav_is_measured_by_its_data():
    voice = bytearray(TTSService._build_mock_wav(duration_sec=3.0))
    voice[4:8] = voice[40:44] = b"\xff" * 4  # độ dài chưa biết lúc bắt đầu gửi
    assert await audio_duration_sec(bytes(voice)) == pytest.approx(3.0)


@needs_ffmpeg
async def test_mp3_narration_is_never_cut(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    """Lời đọc 12 giây trên slide ước lượng 8 giây: cả hai bản dựng phải chờ đọc hết."""
    encode = ["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "mp3", "pipe:1"]
    wav = TTSService._build_mock_wav(duration_sec=12.0)
    mp3 = subprocess.run(encode, input=wav, capture_output=True, check=True).stdout
    durations: list[float] = []

    async def synthesize(self: TTSService, **_options: Any) -> Speech:
        return Speech(mp3, "mp3")

    async def render(self: RemotionClient, deck: SlideDeckSpec, render_options: dict) -> bytes:
        durations.extend(slide.estimated_duration_sec for slide in deck.slides)
        return b"mp4"

    monkeypatch.setattr(TTSService, "synthesize", synthesize)
    monkeypatch.setattr(RemotionClient, "render_video", render)
    lecture = await _lecture(sessions, committed_user, _deck("Một"))
    await _build(api, lecture)

    assert durations == [pytest.approx(12.0 + video_worker.PAUSE_SEC, abs=0.1)]


@needs_ffmpeg
async def test_unreadable_narration_is_an_error():
    with pytest.raises(RuntimeError, match="Cannot read narration audio"):
        await audio_duration_sec(b"not audio")


# --- Bản dựng dự phòng ---


@needs_ffmpeg
async def test_fallback_video_lasts_as_long_as_the_chapters_say(tmp_path):
    png = io.BytesIO()
    Image.new("RGB", (320, 180), "navy").save(png, format="PNG")
    voice = TTSService._build_mock_wav(duration_sec=1.0)

    video = await FFmpegVideoAssembler().assemble([(png.getvalue(), voice, "wav", 2.0)] * 3)

    path = tmp_path / "a.mp4"
    path.write_bytes(video)
    probe = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0"]
    duration = float(subprocess.check_output([*probe, str(path)]))
    assert duration == pytest.approx(6.0, abs=0.2)
