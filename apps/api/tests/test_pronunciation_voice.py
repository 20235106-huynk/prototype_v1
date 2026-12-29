"""Kiểm thử nghiệm thu cho việc nối danh sách cách đọc vào giọng đọc, phí và video (pipe16-voice)."""

import base64
from collections.abc import AsyncGenerator
from typing import Any
from uuid import UUID

import httpx
import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.database import get_db
from app.core.runpod import RunpodQueueClient
from app.domains.auth.models import User, UserRole
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import runs
from app.domains.lectures.models import Lecture, LectureJob, LectureStatus, RunKind
from app.domains.lectures.narration import audio_hash
from app.domains.lectures.schemas import RenderOptions
from app.domains.lectures.source import narration_source_hash, video_input_hash
from app.domains.pronunciations.models import Pronunciation
from app.domains.pronunciations.text import (
    PronunciationEntry,
    deserialize_pronunciations,
    make_pronunciation_rewriter,
    serialize_pronunciations,
    term_lookup_key,
)
from app.main import app
from app.media import RemotionClient, SlideDeckSpec, TTSService
from app.media.captions import sentences_for_tts
from app.media.slide_spec import Caption
from app.workers import common
from app.workers.runs import video as video_worker
from tests.conftest import auth_headers

Sessions = async_sessionmaker[AsyncSession]
VOICE = {"voice": "vi-female-1", "speech_rate": 1.0}
WAV = TTSService._build_mock_wav(duration_sec=4.0)
SEGMENTS = [{"start": 0.0, "end": 1.8}, {"start": 2.0, "end": 3.8}]
# Hash cố định của bộ 2 slide ("Một", "Hai") trước khi có danh sách cách đọc.
LEGACY_VIDEO_HASH = "34c8af013203d7741e066c3e84ba412baebf82c53a444486bfb1fb3ffa87b2c0"


@pytest.fixture(autouse=True)
def fake_services(monkeypatch: pytest.MonkeyPatch) -> None:
    """Thay thế Redis và Remotion để chạy hoàn toàn trong tiến trình."""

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
    """Client API dùng phiên DB thật để khớp với worker."""

    async def real_db() -> AsyncGenerator[AsyncSession, None]:
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = real_db
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test/api/v1",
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
    sessions: Sessions, user: User, deck: SlideDeckSpec | None
) -> Lecture:
    lecture = Lecture(
        user_id=user.id,
        title="Quang hợp",
        deck_json=deck.model_dump(mode="json") if deck is not None else None,
        status=LectureStatus.SLIDES_READY if deck is not None else LectureStatus.DRAFT,
    )
    async with sessions() as db:
        db.add(lecture)
        await db.commit()
    return lecture


async def _add_pronunciation(
    sessions: Sessions, user_id: UUID, term: str, reading: str | None
) -> Pronunciation:
    row = Pronunciation(
        user_id=user_id,
        term=term,
        term_key=term_lookup_key(term),
        reading=reading,
    )
    async with sessions() as db:
        db.add(row)
        await db.commit()
    return row


async def _detail(api: httpx.AsyncClient, lecture: Lecture, headers: dict | None = None) -> dict:
    response = await api.get(f"/lectures/{lecture.id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def _estimate(api: httpx.AsyncClient, lecture: Lecture, headers: dict | None = None) -> dict:
    response = await api.get(f"/lectures/{lecture.id}/estimate", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def _start_video(api: httpx.AsyncClient, lecture: Lecture, **options: Any) -> dict:
    response = await api.post(f"/lectures/{lecture.id}/videos", json=VOICE | options)
    assert response.status_code == 202, response.text
    return response.json()["job"]


async def _build_video(api: httpx.AsyncClient, lecture: Lecture, **options: Any) -> dict:
    job = await _start_video(api, lecture, **options)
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


# --- Hàm chung (câu gốc, câu gửi máy đọc) và cả hai đường TTS ---


def test_sentences_for_tts_applies_rewrite_after_normalize_and_keeps_original():
    s1 = "**ATP** cung cấp năng lượng cho tế bào khi x >= 5."
    s2 = "Phản ứng diễn ra trên màng thylakoid của lục lạp."
    script = f"{s1} {s2}"
    entries = [
        PronunciationEntry("ATP", "a-tê-pê"),
        PronunciationEntry("thylakoid", "thai-la-cô-ít"),
    ]
    rewriter = make_pronunciation_rewriter(entries)
    assert rewriter is not None
    assert make_pronunciation_rewriter([]) is None

    pairs = sentences_for_tts(script, "vi", rewrite=rewriter)
    assert pairs == [
        (s1, "a-tê-pê cung cấp năng lượng cho tế bào khi x ≥ 5."),
        (s2, "Phản ứng diễn ra trên màng thai-la-cô-ít của lục lạp."),
    ]
    # Không truyền rewrite thì giữ nguyên hành vi cũ.
    assert sentences_for_tts(script, "vi") == [
        (s1, "ATP cung cấp năng lượng cho tế bào khi x ≥ 5."),
        (s2, "Phản ứng diễn ra trên màng thylakoid của lục lạp."),
    ]


async def test_tts_runpod_sends_rewritten_sentences_and_keeps_original_captions(
    monkeypatch: pytest.MonkeyPatch,
):
    s1 = "**ATP** cung cấp năng lượng cho tế bào khi x >= 5."
    s2 = "Phản ứng diễn ra trên màng thylakoid của lục lạp."
    script = f"{s1} {s2}"
    entries = [
        PronunciationEntry("ATP", "a-tê-pê"),
        PronunciationEntry("thylakoid", "thai-la-cô-ít"),
    ]
    sent: dict[str, Any] = {}

    async def fake_run(self: RunpodQueueClient, payload: dict, **_options: Any) -> dict:
        sent.update(payload)
        return {
            "audio_base64": base64.b64encode(WAV).decode(),
            "format": "wav",
            "segments": SEGMENTS,
        }

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", "runpod_queue")
    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", fake_run)

    speech = await TTSService().synthesize(
        text=script,
        voice="vi-female-1",
        language="vi",
        speech_rate=1.0,
        rewrite=make_pronunciation_rewriter(entries),
    )

    expected_spoken = [
        "a-tê-pê cung cấp năng lượng cho tế bào khi x ≥ 5.",
        "Phản ứng diễn ra trên màng thai-la-cô-ít của lục lạp.",
    ]
    assert sent["sentences"] == expected_spoken
    assert sent["text"] == " ".join(expected_spoken)
    # Phụ đề phải lấy câu gốc chưa thay cách đọc.
    assert speech.captions == [
        Caption(text=s1, start=0.0, end=1.8),
        Caption(text=s2, start=2.0, end=3.8),
    ]


async def test_tts_openai_http_sends_same_rewritten_text(monkeypatch: pytest.MonkeyPatch):
    s1 = "**ATP** cung cấp năng lượng cho tế bào khi x >= 5."
    s2 = "Phản ứng diễn ra trên màng thylakoid của lục lạp."
    script = f"{s1} {s2}"
    entries = [
        PronunciationEntry("ATP", "a-tê-pê"),
        PronunciationEntry("thylakoid", "thai-la-cô-ít"),
    ]
    sent_json: dict[str, Any] = {}

    async def fake_post(
        self: httpx.AsyncClient, url: str, *, json: dict | None = None, **_kwargs: Any
    ) -> httpx.Response:
        if json is not None:
            sent_json.update(json)
        return httpx.Response(
            200,
            content=WAV,
            headers={"content-type": "audio/wav"},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", "openai_http")
    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    await TTSService().synthesize(
        text=script,
        voice="vi-female-1",
        language="vi",
        speech_rate=1.0,
        rewrite=make_pronunciation_rewriter(entries),
    )

    expected = (
        "a-tê-pê cung cấp năng lượng cho tế bào khi x ≥ 5. "
        "Phản ứng diễn ra trên màng thai-la-cô-ít của lục lạp."
    )
    assert sent_json["input"] == expected


def test_serialize_and_deserialize_pronunciations_handle_old_data():
    entries = [
        PronunciationEntry("ATP", "a-tê-pê"),
        PronunciationEntry("thylakoid", None),
    ]
    raw = serialize_pronunciations(entries)
    assert raw == [
        {"term": "ATP", "reading": "a-tê-pê"},
        {"term": "thylakoid", "reading": None},
    ]
    assert deserialize_pronunciations(raw) == entries
    assert deserialize_pronunciations(None) == []
    assert deserialize_pronunciations([]) == []


# --- Dấu vết audio_hash và video_input_hash giữ tương thích ngược ---


def test_audio_hash_backward_compatible_and_sensitive_to_effective_changes():
    opts = {"voice": "vi-female-1", "language": "vi", "speech_rate": 1.0}
    multiline = "Quang hợp tạo ra ATP.\n\n  Ánh sáng rất quan trọng."
    base = audio_hash(multiline, **opts)

    # Danh sách trống, từ không có trong slide, hoặc "Đọc đúng rồi" (reading=None): giữ nguyên từng byte.
    assert audio_hash(multiline, **opts, pronunciations=[]) == base
    assert (
        audio_hash(multiline, **opts, pronunciations=[PronunciationEntry("DNA", "đi-en-ây")])
        == base
    )
    assert audio_hash(multiline, **opts, pronunciations=[PronunciationEntry("ATP", None)]) == base

    # Mục viết hoa toàn bộ không khớp chữ thường: giữ nguyên từng byte.
    lower_script = "Phân tử atp trong tế bào."
    lower_base = audio_hash(lower_script, **opts)
    assert (
        audio_hash(lower_script, **opts, pronunciations=[PronunciationEntry("ATP", "a-tê-pê")])
        == lower_base
    )

    # Có thay đổi thực sự: hash đổi; đổi cách đọc thì hash đổi tiếp; gỡ đi thì quay lại đúng base.
    changed = audio_hash(
        multiline, **opts, pronunciations=[PronunciationEntry("ATP", "a-tê-pê")]
    )
    changed_again = audio_hash(
        multiline, **opts, pronunciations=[PronunciationEntry("ATP", "ây-ti-pi")]
    )
    assert changed != base
    assert changed_again != base
    assert changed_again != changed

    # Từ nằm trong Markdown vẫn đổi hash vì chuẩn hóa trước rồi mới thay cách đọc.
    md_script = "Năng lượng từ **ATP**."
    assert audio_hash(md_script, **opts) != audio_hash(
        md_script, **opts, pronunciations=[PronunciationEntry("ATP", "a-tê-pê")]
    )


def test_video_input_hash_backward_compatible_and_ignores_hidden_slides():
    options = RenderOptions()
    legacy_deck = _deck("Một", "Hai")
    assert video_input_hash(legacy_deck, options, "vi") == LEGACY_VIDEO_HASH
    assert video_input_hash(legacy_deck, options, "vi", []) == LEGACY_VIDEO_HASH
    assert (
        video_input_hash(
            legacy_deck, options, "vi", [PronunciationEntry("ATP", "a-tê-pê")]
        )
        == LEGACY_VIDEO_HASH
    )

    # Slide 1 hiện có ATP, slide 2 ẩn có Python.
    deck = _deck(
        "Quang hợp tạo ATP.",
        "Học ngôn ngữ Python.",
        overrides={2: {"hidden_from_video": True}},
    )
    base = video_input_hash(deck, options, "vi")

    # Đổi cách đọc của từ chỉ nằm trên slide ẩn: không làm đổi hash.
    assert (
        video_input_hash(deck, options, "vi", [PronunciationEntry("Python", "pai-thơn")])
        == base
    )
    # Đánh dấu "Đọc đúng rồi" trên slide hiện: không làm đổi hash.
    assert (
        video_input_hash(deck, options, "vi", [PronunciationEntry("ATP", None)]) == base
    )
    # Đổi cách đọc của từ trên slide hiện: làm đổi hash.
    assert (
        video_input_hash(deck, options, "vi", [PronunciationEntry("ATP", "a-tê-pê")])
        != base
    )


# --- Đổi một từ chỉ đọc lại và tính phí các slide có từ đó ---


async def test_changing_pronunciation_revoices_and_charges_only_matching_slides(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    deck = _deck(
        "Phản ứng tạo ra ATP trong tế bào.",
        "Lá cây hấp thụ ánh sáng mặt trời.",
        "ATP và màng thylakoid tham gia quang hợp.",
    )
    # Bật đường Runpod giả để ghi nhận đúng câu đã gửi sang TTS.
    sent_payloads: list[dict[str, Any]] = []

    async def fake_run(self: RunpodQueueClient, payload: dict, **_options: Any) -> dict:
        sent_payloads.append(payload)
        return {"audio_base64": base64.b64encode(WAV).decode(), "format": "wav"}

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", "runpod_queue")
    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", fake_run)

    lecture = await _lecture(sessions, committed_user, deck)
    await _build_video(api, lecture)
    sent_payloads.clear()

    # Thêm từ không có trong bài: không cũ, không đọc lại slide nào.
    await _add_pronunciation(sessions, committed_user.id, "DNA", "đi-en-ây")
    assert (await _detail(api, lecture))["video_outdated"] is False
    est_unrelated = await _estimate(api, lecture)
    assert est_unrelated["video_update"]["revoice_slide_ids"] == []
    assert est_unrelated["video_cost"] == 2

    # Đánh dấu "Đọc đúng rồi" cho thylakoid: không cũ, không đọc lại.
    await _add_pronunciation(sessions, committed_user.id, "thylakoid", None)
    assert (await _detail(api, lecture))["video_outdated"] is False
    est_ok = await _estimate(api, lecture)
    assert est_ok["video_update"]["revoice_slide_ids"] == []

    # Đổi cách đọc cho ATP: chỉ s1 và s3 bị ảnh hưởng -> phí = 2 + 2 = 4 credit.
    await _add_pronunciation(sessions, committed_user.id, "ATP", "a-tê-pê")
    assert (await _detail(api, lecture))["video_outdated"] is True
    est = await _estimate(api, lecture)
    assert est["video_update"]["revoice_slide_ids"] == ["s1", "s3"]
    assert est["video_cost"] == 4

    # start_run trừ đúng số credit như /estimate và chỉ gọi TTS cho s1, s3 với chữ đã thay.
    job = await _build_video(api, lecture, expected_cost=est["video_cost"])
    assert job["credit_cost"] == est["video_cost"] == 4
    assert await _amounts(sessions, committed_user) == [-15, -4]
    spoken_texts = sorted(p["text"] for p in sent_payloads)
    assert spoken_texts == sorted(
        [
            "Phản ứng tạo ra a-tê-pê trong tế bào.",
            "a-tê-pê và màng thylakoid tham gia quang hợp.",
        ]
    )

    # Sau khi dựng xong: hết báo cũ và narration_script vẫn giữ nguyên chữ chuẩn.
    after = await _detail(api, lecture)
    assert after["video_outdated"] is False
    assert [s["narration_script"] for s in after["deck"]["slides"]] == [
        "Phản ứng tạo ra ATP trong tế bào.",
        "Lá cây hấp thụ ánh sáng mặt trời.",
        "ATP và màng thylakoid tham gia quang hợp.",
    ]


# --- Chụp danh sách vào job.run_input và job cũ không có bản chụp ---


async def test_video_run_snapshots_pronunciations_and_ignores_edits_during_build(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    lecture = await _lecture(sessions, committed_user, _deck("Phản ứng tạo ra ATP."))
    entry = await _add_pronunciation(sessions, committed_user.id, "ATP", "a-tê-pê")

    sent_texts: list[str] = []

    async def fake_run(self: RunpodQueueClient, payload: dict, **_options: Any) -> dict:
        sent_texts.append(payload["text"])
        return {"audio_base64": base64.b64encode(WAV).decode(), "format": "wav"}

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", "runpod_queue")
    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", fake_run)

    # Bấm dựng video (chưa chạy worker): bản chụp phải nằm trong job.run_input.
    job = await _start_video(api, lecture)
    async with sessions() as db:
        row_job = await db.get_one(LectureJob, UUID(job["id"]))
    assert row_job.run_input["pronunciations"] == [{"term": "ATP", "reading": "a-tê-pê"}]

    # Giáo viên sửa cách đọc trong lúc job đang chờ/dựng.
    async with sessions() as db:
        saved_entry = await db.get_one(Pronunciation, entry.id)
        saved_entry.reading = "ây-ti-pi"
        await db.commit()

    # Worker chạy phải dùng đúng bản chụp "a-tê-pê", không dùng "ây-ti-pi".
    assert await video_worker.run_video({}, job["id"]) == "completed"
    assert sent_texts == ["Phản ứng tạo ra a-tê-pê."]

    # Sau khi dựng xong, danh sách hiện tại khác bản chụp nên video bị báo cũ.
    assert (await _detail(api, lecture))["video_outdated"] is True


async def test_old_video_job_without_pronunciation_snapshot_uses_empty_list(
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    deck = _deck("Phản ứng tạo ra ATP.")
    lecture = await _lecture(sessions, committed_user, deck)
    await _add_pronunciation(sessions, committed_user.id, "ATP", "a-tê-pê")

    # Tạo job kiểu cũ không có khóa "pronunciations" trong run_input.
    old_job = LectureJob(
        lecture_id=lecture.id,
        user_id=committed_user.id,
        kind=RunKind.VIDEO,
        credit_cost=15,
        deck_snapshot=deck.model_dump(mode="json"),
        render_options=RenderOptions().model_dump(mode="json"),
        run_input={"video": VOICE, "language": "vi"},
        input_hash=video_input_hash(deck, RenderOptions(), "vi"),
    )
    async with sessions() as db:
        db.add(old_job)
        await db.commit()

    sent_texts: list[str] = []

    async def fake_run(self: RunpodQueueClient, payload: dict, **_options: Any) -> dict:
        sent_texts.append(payload["text"])
        return {"audio_base64": base64.b64encode(WAV).decode(), "format": "wav"}

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", "runpod_queue")
    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", fake_run)

    assert await video_worker.run_video({}, str(old_job.id)) == "completed"
    # Job cũ coi danh sách trống nên gửi nguyên chữ "ATP".
    assert sent_texts == ["Phản ứng tạo ra ATP."]


# --- Nghe thử dùng danh sách hiện tại và video dùng lại đoạn đã nghe thử ---


async def test_preview_uses_current_pronunciations_and_video_reuses_audio(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    lecture = await _lecture(sessions, committed_user, _deck("Phản ứng tạo ra ATP."))
    entry = await _add_pronunciation(sessions, committed_user.id, "ATP", "a-tê-pê")

    sent_texts: list[str] = []

    async def fake_run(self: RunpodQueueClient, payload: dict, **_options: Any) -> dict:
        sent_texts.append(payload["text"])
        return {"audio_base64": base64.b64encode(WAV).decode(), "format": "wav"}

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", "runpod_queue")
    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", fake_run)

    # Nghe thử dùng danh sách hiện tại.
    resp = await api.post(
        f"/lectures/{lecture.id}/narration/preview",
        json={"slide_id": "s1", **VOICE},
    )
    assert resp.status_code == 200, resp.text
    assert sent_texts == ["Phản ứng tạo ra a-tê-pê."]

    # Dựng video ngay sau đó: mã audio_hash khớp nên dùng lại file nghe thử, không gọi TTS nữa.
    await _build_video(api, lecture)
    assert sent_texts == ["Phản ứng tạo ra a-tê-pê."]

    # Đổi cách đọc rồi nghe thử lại: gọi TTS với cách đọc mới; narration_script không bị sửa.
    async with sessions() as db:
        saved = await db.get_one(Pronunciation, entry.id)
        saved.reading = "ây-ti-pi"
        await db.commit()

    resp2 = await api.post(
        f"/lectures/{lecture.id}/narration/preview",
        json={"slide_id": "s1", **VOICE},
    )
    assert resp2.status_code == 200, resp2.text
    assert sent_texts == ["Phản ứng tạo ra a-tê-pê.", "Phản ứng tạo ra ây-ti-pi."]
    detail = await _detail(api, lecture)
    assert detail["deck"]["slides"][0]["narration_script"] == "Phản ứng tạo ra ATP."


# --- Admin mở bài vẫn dùng danh sách của chủ bài (lecture.user_id) ---


async def test_admin_uses_lecture_owner_pronunciations_not_own(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
):
    admin = User(
        email=f"admin-{committed_user.id}@example.com",
        hashed_password="not-a-real-hash",
        role=UserRole.ADMIN,
        credit_balance=30,
    )
    async with sessions() as db:
        db.add(admin)
        await db.commit()

    try:
        lecture = await _lecture(
            sessions, committed_user, _deck("Phản ứng tạo ATP bằng Python.")
        )
        await _build_video(api, lecture)

        # Chủ bài thêm ATP; Admin thêm Python.
        await _add_pronunciation(sessions, committed_user.id, "ATP", "a-tê-pê")
        await _add_pronunciation(sessions, admin.id, "Python", "pai-thơn")

        admin_hdrs = auth_headers(admin)
        detail = await _detail(api, lecture, headers=admin_hdrs)
        estimate = await _estimate(api, lecture, headers=admin_hdrs)

        # Kết quả phải theo danh sách của chủ bài: ATP đã có, Python chưa có, video bị cũ do ATP.
        assert detail["video_outdated"] is True
        assert detail["unchecked_terms"] == [{"slide_id": "s1", "terms": ["Python"]}]
        assert estimate["video_update"]["revoice_slide_ids"] == ["s1"]
        assert estimate["video_cost"] == 3
    finally:
        async with sessions() as db:
            row = await db.get(User, admin.id)
            if row is not None:
                await db.delete(row)
                await db.commit()


# --- unchecked_terms trên LectureDetail ---


async def test_lecture_detail_unchecked_terms_filters_known_hidden_and_clean_slides(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
):
    # Bài nháp chưa có deck -> unchecked_terms rỗng.
    draft = await _lecture(sessions, committed_user, None)
    assert (await _detail(api, draft))["unchecked_terms"] == []

    deck = _deck(
        "Lá cây hấp thụ ánh sáng mặt trời.",  # không có từ khó -> không xuất hiện
        "Phản ứng tạo ATP trên màng thylakoid.",  # có 2 từ khó
        "Ngôn ngữ Python rất phổ biến.",  # bị ẩn khỏi video -> không xuất hiện
        "",  # lời đọc rỗng -> không xuất hiện
        overrides={3: {"hidden_from_video": True}},
    )
    lecture = await _lecture(sessions, committed_user, deck)

    first = await _detail(api, lecture)
    assert first["unchecked_terms"] == [{"slide_id": "s2", "terms": ["ATP", "thylakoid"]}]

    # Đánh dấu "Đọc đúng rồi" cho ATP -> biến mất khỏi unchecked_terms.
    await _add_pronunciation(sessions, committed_user.id, "ATP", None)
    second = await _detail(api, lecture)
    assert second["unchecked_terms"] == [{"slide_id": "s2", "terms": ["thylakoid"]}]

    # Thêm cách đọc cho thylakoid -> slide không còn từ nào nên biến mất khỏi unchecked_terms.
    await _add_pronunciation(sessions, committed_user.id, "thylakoid", "thai-la-cô-ít")
    third = await _detail(api, lecture)
    assert third["unchecked_terms"] == []


# --- Mỗi yêu cầu chỉ đọc bảng pronunciations tối đa 1 lần ---


async def test_pronunciations_queried_at_most_once_per_request(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
):
    deck = _deck(
        "Slide một có ATP.",
        "Slide hai có DNA.",
        "Slide ba có RNA.",
        "Slide bốn có thylakoid.",
        "Slide năm có Python.",
    )
    lecture = await _lecture(sessions, committed_user, deck)
    await _add_pronunciation(sessions, committed_user.id, "ATP", "a-tê-pê")
    await _build_video(api, lecture)

    # Đếm mọi câu SQL SELECT đọc bảng pronunciations qua engine dùng chung với sessions.
    async with sessions() as db:
        sync_engine = db.get_bind()  # phiên async trả về engine đồng bộ
    pronunciation_queries: list[str] = []

    def _on_execute(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        if "FROM pronunciations" in statement or "from pronunciations" in statement.lower():
            pronunciation_queries.append(statement)

    event.listen(sync_engine, "before_cursor_execute", _on_execute)
    try:
        pronunciation_queries.clear()
        await _detail(api, lecture)
        assert len(pronunciation_queries) == 1

        pronunciation_queries.clear()
        await _estimate(api, lecture)
        assert len(pronunciation_queries) == 1

        pronunciation_queries.clear()
        resp = await api.post(
            f"/lectures/{lecture.id}/narration/preview",
            json={"slide_id": "s1", **VOICE},
        )
        assert resp.status_code == 200, resp.text
        assert len(pronunciation_queries) == 1

        pronunciation_queries.clear()
        job = await _start_video(api, lecture)
        assert len(pronunciation_queries) == 1

        # Worker chạy từ bản chụp, không được đọc bảng pronunciations từ DB.
        pronunciation_queries.clear()
        assert await video_worker.run_video({}, job["id"]) == "completed"
        assert len(pronunciation_queries) == 0
    finally:
        event.remove(sync_engine, "before_cursor_execute", _on_execute)
