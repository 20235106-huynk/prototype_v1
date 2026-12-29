"""Kiểm thử API tra cứu giọng đọc đã lưu cho từng cảnh (fe19-audio)."""

import asyncio
import hashlib
import json
from typing import Any
from uuid import uuid4

import httpx
import pytest
from botocore.exceptions import ClientError, EndpointConnectionError, ReadTimeoutError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import LocalStorageProvider, S3StorageProvider, get_private_storage
from app.domains.auth.models import User, UserRole
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import narration
from app.domains.lectures.models import Lecture, LectureStatus
from app.domains.lectures.narration import _audio_base, voice_slide
from app.domains.lectures.source import narration_source_hash
from app.domains.pronunciations.models import Pronunciation
from app.domains.pronunciations.text import term_lookup_key
from app.media import SlideDeckSpec, TTSService
from app.media.slide_spec import Caption
from app.media.tts import Speech
from tests.conftest import auth_headers, signed_key

LECTURES = "/api/v1/lectures"
VOICE = "vi-female-1"
RATE = 1.0
WAV_4S = TTSService._build_mock_wav(duration_sec=4.0)
WAV_2S = TTSService._build_mock_wav(duration_sec=2.0)
CAPTIONS = [
    Caption(text="Quang hợp cần ánh sáng mặt trời.", start=0.0, end=2.0),
    Caption(text="Cây xanh tạo ra khí oxy.", start=2.1, end=3.9),
]


def _deck(
    *scripts: str,
    hidden: set[int] | None = None,
) -> dict[str, Any]:
    slides = [
        {
            "slide_id": f"s{i}",
            "slide_number": i,
            "title": f"Ý {i}",
            "narration_script": script,
            "hidden_from_video": i in (hidden or set()),
        }
        for i, script in enumerate(scripts, start=1)
    ]
    deck = SlideDeckSpec.model_validate({"deck_title": "Quang hợp", "slides": slides})
    for slide in deck.slides:
        if slide.narration_script:
            slide.narration_source_hash = narration_source_hash(slide)
    return deck.model_dump(mode="json")


async def _lecture(
    db: AsyncSession,
    user: User,
    deck: dict[str, Any] | None,
    *,
    language: str = "vi",
) -> Lecture:
    lecture = Lecture(
        user_id=user.id,
        title="Quang hợp",
        language=language,
        deck_json=deck,
        status=LectureStatus.SLIDES_READY if deck is not None else LectureStatus.DRAFT,
    )
    db.add(lecture)
    await db.commit()
    return lecture


def _audio_url(lecture_id: Any, *, voice: str | None = VOICE, speech_rate: float | None = RATE) -> str:
    params = []
    if voice is not None:
        params.append(f"voice={voice}")
    if speech_rate is not None:
        params.append(f"speech_rate={speech_rate}")
    query = f"?{'&'.join(params)}" if params else ""
    return f"{LECTURES}/{lecture_id}/narration/audio{query}"


def _unvoiced(text: str) -> dict[str, Any]:
    return {"text": text, "audio_url": None, "start": None, "end": None}


def _s3_error(code: str, operation: str = "HeadObject") -> ClientError:
    return ClientError({"Error": {"Code": code}}, operation)


# --- Kiểm tra StorageProvider.exists ---


async def test_local_storage_exists():
    storage = get_private_storage()
    key = f"lectures/{uuid4()}/audio/sample.wav"
    assert await storage.exists(key) is False
    await storage.upload_bytes(key, WAV_2S, content_type="audio/wav")
    assert await storage.exists(key) is True


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (None, True),
        (_s3_error("404"), False),
        (_s3_error("NoSuchKey"), False),
    ],
    ids=["present", "404", "no-such-key"],
)
async def test_s3_storage_exists_returns_bool(
    monkeypatch: pytest.MonkeyPatch, error: ClientError | None, expected: bool
):
    provider = S3StorageProvider(private=True)
    calls: list[dict[str, Any]] = []

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_args: Any) -> None:
            return None

        async def head_object(self, **kwargs: Any) -> dict[str, Any]:
            calls.append(kwargs)
            if error is not None:
                raise error
            return {}

    monkeypatch.setattr(provider._session, "client", lambda **_kw: FakeClient())
    assert await provider.exists("lectures/1/audio/a.wav") is expected
    assert calls == [{"Bucket": provider.bucket, "Key": "lectures/1/audio/a.wav"}]


@pytest.mark.parametrize("code", ["AccessDenied", "SlowDown", "NoSuchBucket"])
async def test_s3_storage_exists_propagates_real_errors(
    monkeypatch: pytest.MonkeyPatch, code: str
):
    provider = S3StorageProvider(private=True)

    class FakeClient:
        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_args: Any) -> None:
            return None

        async def head_object(self, **_kwargs: Any) -> dict[str, Any]:
            raise _s3_error(code)

    monkeypatch.setattr(provider._session, "client", lambda **_kw: FakeClient())
    with pytest.raises(ClientError):
        await provider.exists("lectures/1/audio/a.wav")


# --- Hành vi cơ bản: có giọng, chưa có giọng, slide ẩn, lời đọc rỗng, chưa có slide ---


async def test_returns_all_slides_in_order_including_hidden_and_missing(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    deck_dict = _deck(
        "Quang hợp cần ánh sáng mặt trời. Cây xanh tạo ra khí oxy.",
        "Slide chưa có giọng.",
        "",
        "Slide ẩn nhưng đã có giọng.",
        hidden={4},
    )
    lecture = await _lecture(db_session, normal_user, deck_dict)
    deck = SlideDeckSpec.model_validate(deck_dict)

    async def synthesize(self: TTSService, *, text: str, **_opts: Any) -> Speech:
        if "Slide ẩn" in text:
            return Speech(WAV_2S, "wav", None)
        return Speech(WAV_4S, "wav", CAPTIONS)

    monkeypatch.setattr(TTSService, "synthesize", synthesize)
    await voice_slide(lecture.id, deck.slides[0], voice=VOICE, language="vi", speech_rate=RATE)
    await voice_slide(lecture.id, deck.slides[3], voice=VOICE, language="vi", speech_rate=RATE)

    response = await client.get(_audio_url(lecture.id), headers=user_headers)
    assert response.status_code == 200, response.text
    scenes = response.json()["scenes"]
    assert [scene["slide_id"] for scene in scenes] == ["s1", "s2", "s3", "s4"]

    # s1: có giọng kèm phụ đề
    assert signed_key(scenes[0]["audio_url"]) == deck.slides[0].audio_key
    assert scenes[0]["duration_sec"] == pytest.approx(4.0, abs=0.1)
    assert scenes[0]["captions"] == [c.model_dump(mode="json") for c in CAPTIONS]

    # s2: có lời đọc nhưng chưa có giọng
    assert scenes[1] == {
        "slide_id": "s2",
        "audio_url": None,
        "duration_sec": None,
        "captions": None,
        "sentences": [_unvoiced("Slide chưa có giọng.")],
    }

    # s3: lời đọc rỗng
    assert scenes[2] == {
        "slide_id": "s3",
        "audio_url": None,
        "duration_sec": None,
        "captions": None,
        "sentences": [],
    }

    # s4: slide ẩn vẫn trả đúng giọng đã lưu (không có phụ đề -> captions là None)
    assert signed_key(scenes[3]["audio_url"]) == deck.slides[3].audio_key
    assert scenes[3]["duration_sec"] == pytest.approx(2.0, abs=0.1)
    assert scenes[3]["captions"] is None


async def test_lecture_without_slides_returns_409_not_ready(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
):
    lecture = await _lecture(db_session, normal_user, None)
    response = await client.get(_audio_url(lecture.id), headers=user_headers)
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "not_ready"


@pytest.mark.parametrize(
    "query",
    [
        f"voice={VOICE}&speech_rate=0.5",
        f"voice={VOICE}&speech_rate=1.5",
        f"voice={'a' * 65}&speech_rate=1.0",
    ],
    ids=["rate-too-low", "rate-too-high", "voice-too-long"],
)
async def test_rejects_out_of_range_query_params(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    query: str,
):
    lecture = await _lecture(db_session, normal_user, _deck("Một"))
    response = await client.get(
        f"{LECTURES}/{lecture.id}/narration/audio?{query}", headers=user_headers
    )
    assert response.status_code == 422, response.text


# --- Đổi voice, speech_rate, cách đọc thì về null ---


async def test_changing_voice_rate_or_pronunciation_returns_null(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
):
    deck_dict = _deck("Phân tử DNA lưu giữ thông tin di truyền.")
    lecture = await _lecture(db_session, normal_user, deck_dict)
    deck = SlideDeckSpec.model_validate(deck_dict)
    await voice_slide(lecture.id, deck.slides[0], voice=VOICE, language="vi", speech_rate=1.0)

    # Khớp voice và speech_rate -> có giọng
    ok = await client.get(_audio_url(lecture.id, voice=VOICE, speech_rate=1.0), headers=user_headers)
    assert ok.status_code == 200
    assert ok.json()["scenes"][0]["audio_url"] is not None

    # Đổi voice -> null
    diff_voice = await client.get(
        _audio_url(lecture.id, voice="vi-male-1", speech_rate=1.0), headers=user_headers
    )
    assert diff_voice.status_code == 200
    assert diff_voice.json()["scenes"][0] == {
        "slide_id": "s1",
        "audio_url": None,
        "duration_sec": None,
        "captions": None,
        "sentences": [_unvoiced("Phân tử DNA lưu giữ thông tin di truyền.")],
    }

    # Đổi speech_rate -> null
    diff_rate = await client.get(
        _audio_url(lecture.id, voice=VOICE, speech_rate=1.2), headers=user_headers
    )
    assert diff_rate.status_code == 200
    assert diff_rate.json()["scenes"][0]["audio_url"] is None

    # Thêm cách đọc cho DNA -> audio_hash đổi -> null
    db_session.add(
        Pronunciation(
            user_id=normal_user.id,
            term="DNA",
            term_key=term_lookup_key("DNA"),
            reading="đê en a",
        )
    )
    await db_session.commit()

    after_pron = await client.get(
        _audio_url(lecture.id, voice=VOICE, speech_rate=1.0), headers=user_headers
    )
    assert after_pron.status_code == 200
    assert after_pron.json()["scenes"][0] == {
        "slide_id": "s1",
        "audio_url": None,
        "duration_sec": None,
        "captions": None,
        "sentences": [_unvoiced("Phân tử DNA lưu giữ thông tin di truyền.")],
    }


# --- Không gọi TTS, không trừ credit, không tính lượt, không ghi DB ---


async def test_never_calls_tts_charges_counts_or_mutates_db(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    deck_dict = _deck("Slide chưa có giọng một.", "Slide chưa có giọng hai.")
    lecture = await _lecture(db_session, normal_user, deck_dict)
    version_before = lecture.content_version
    balance_before = normal_user.credit_balance
    count_before = normal_user.daily_preview_count

    async def forbid_tts(self: TTSService, **_opts: Any) -> Speech:
        raise AssertionError("GET /narration/audio không được phép gọi TTS")

    monkeypatch.setattr(TTSService, "synthesize", forbid_tts)

    response = await client.get(_audio_url(lecture.id), headers=user_headers)
    assert response.status_code == 200, response.text
    assert all(scene["audio_url"] is None for scene in response.json()["scenes"])

    await db_session.refresh(normal_user)
    await db_session.refresh(lecture)
    txs = list(
        await db_session.scalars(
            select(CreditTransaction).where(CreditTransaction.user_id == normal_user.id)
        )
    )
    assert normal_user.credit_balance == balance_before
    assert normal_user.daily_preview_count == count_before
    assert txs == []
    assert lecture.content_version == version_before
    assert lecture.deck_json == deck_dict


# --- Nhanh nhờ file nhỏ: không tải file âm thanh khi có duration_sec và ext ---


async def test_metadata_fast_path_does_not_download_audio_bytes(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    deck_dict = _deck("Slide có phụ đề.", "Slide không phụ đề.")
    lecture = await _lecture(db_session, normal_user, deck_dict)
    deck = SlideDeckSpec.model_validate(deck_dict)

    async def synthesize(self: TTSService, *, text: str, **_opts: Any) -> Speech:
        if "có phụ đề" in text:
            return Speech(WAV_4S, "wav", CAPTIONS)
        return Speech(WAV_2S, "wav", None)

    monkeypatch.setattr(TTSService, "synthesize", synthesize)
    await voice_slide(lecture.id, deck.slides[0], voice=VOICE, language="vi", speech_rate=RATE)
    await voice_slide(lecture.id, deck.slides[1], voice=VOICE, language="vi", speech_rate=RATE)

    downloaded: list[str] = []
    checked: list[str] = []
    orig_download = LocalStorageProvider.download_bytes
    orig_exists = LocalStorageProvider.exists

    async def watched_download(self: LocalStorageProvider, key: str) -> bytes:
        downloaded.append(key)
        return await orig_download(self, key)

    async def watched_exists(self: LocalStorageProvider, key: str) -> bool:
        checked.append(key)
        return await orig_exists(self, key)

    monkeypatch.setattr(LocalStorageProvider, "download_bytes", watched_download)
    monkeypatch.setattr(LocalStorageProvider, "exists", watched_exists)

    response = await client.get(_audio_url(lecture.id), headers=user_headers)
    assert response.status_code == 200, response.text
    scenes = response.json()["scenes"]

    assert scenes[0]["duration_sec"] == pytest.approx(4.0, abs=0.1)
    assert scenes[0]["captions"] == [c.model_dump(mode="json") for c in CAPTIONS]
    assert scenes[1]["duration_sec"] == pytest.approx(2.0, abs=0.1)
    assert scenes[1]["captions"] is None

    # Chỉ tải file .captions.json, tuyệt đối không tải file .wav/.mp3
    assert downloaded and all(key.endswith(".captions.json") for key in downloaded)
    assert set(checked) == {deck.slides[0].audio_key, deck.slides[1].audio_key}


# --- File cũ thiếu duration_sec hoặc không có file nhỏ vẫn trả đúng ---


async def test_legacy_files_without_duration_meta_still_return_audio(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
):
    deck_dict = _deck("File cũ có phụ đề thiếu duration.", "File cũ không có file phụ đề.")
    lecture = await _lecture(db_session, normal_user, deck_dict)
    deck = SlideDeckSpec.model_validate(deck_dict)
    storage = get_private_storage()

    # Slide 1: có .wav và .captions.json kiểu cũ (chỉ có audio_sha256 và captions, thiếu duration_sec/ext)
    base1 = _audio_base(lecture.id, deck.slides[0], voice=VOICE, language="vi", speech_rate=RATE)
    await storage.upload_bytes(f"{base1}.wav", WAV_4S, content_type="audio/wav")
    legacy_meta = {
        "audio_sha256": hashlib.sha256(WAV_4S).hexdigest(),
        "captions": [c.model_dump(mode="json") for c in CAPTIONS],
    }
    await storage.upload_bytes(
        f"{base1}.captions.json",
        json.dumps(legacy_meta, ensure_ascii=False).encode("utf-8"),
        content_type="application/json",
    )

    # Slide 2: chỉ có .wav, không có .captions.json
    base2 = _audio_base(lecture.id, deck.slides[1], voice=VOICE, language="vi", speech_rate=RATE)
    await storage.upload_bytes(f"{base2}.wav", WAV_2S, content_type="audio/wav")

    response = await client.get(_audio_url(lecture.id), headers=user_headers)
    assert response.status_code == 200, response.text
    scenes = response.json()["scenes"]

    assert signed_key(scenes[0]["audio_url"]) == f"{base1}.wav"
    assert scenes[0]["duration_sec"] == pytest.approx(4.0, abs=0.1)
    assert scenes[0]["captions"] == [c.model_dump(mode="json") for c in CAPTIONS]

    assert signed_key(scenes[1]["audio_url"]) == f"{base2}.wav"
    assert scenes[1]["duration_sec"] == pytest.approx(2.0, abs=0.1)
    assert scenes[1]["captions"] is None


# --- File nhỏ còn mà âm thanh mất thì trả null ---


async def test_orphan_metadata_without_audio_file_returns_null(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
):
    deck_dict = _deck("Âm thanh bị xóa mất.")
    lecture = await _lecture(db_session, normal_user, deck_dict)
    deck = SlideDeckSpec.model_validate(deck_dict)
    await voice_slide(lecture.id, deck.slides[0], voice=VOICE, language="vi", speech_rate=RATE)

    # Xóa file âm thanh nhưng giữ lại file .captions.json
    await get_private_storage().delete_key(deck.slides[0].audio_key)

    response = await client.get(_audio_url(lecture.id), headers=user_headers)
    assert response.status_code == 200, response.text
    assert response.json()["scenes"] == [
        {
            "slide_id": "s1",
            "audio_url": None,
            "duration_sec": None,
            "captions": None,
            "sentences": [_unvoiced("Âm thanh bị xóa mất.")],
        }
    ]


# --- Kho lỗi thì 503 với câu tiếng Việt, không coi là chưa có giọng ---


@pytest.mark.parametrize(
    "error",
    [
        _s3_error("SlowDown", "GetObject"),
        _s3_error("AccessDenied", "GetObject"),
        EndpointConnectionError(endpoint_url="http://s3"),
        ReadTimeoutError(endpoint_url="http://s3"),
        OSError("disk unavailable"),
    ],
    ids=["slow-down", "access-denied", "endpoint", "read-timeout", "os-error"],
)
async def test_storage_error_on_metadata_returns_503(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
):
    lecture = await _lecture(db_session, normal_user, _deck("Một"))

    async def broken_download(self: LocalStorageProvider, key: str) -> bytes:
        raise error

    monkeypatch.setattr(LocalStorageProvider, "download_bytes", broken_download)

    response = await client.get(_audio_url(lecture.id), headers=user_headers)
    assert response.status_code == 503, response.text
    detail = response.json()["detail"]
    assert isinstance(detail, str) and len(detail.strip()) > 0


async def test_storage_error_on_exists_returns_503(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    deck_dict = _deck("Một")
    lecture = await _lecture(db_session, normal_user, deck_dict)
    deck = SlideDeckSpec.model_validate(deck_dict)
    await voice_slide(lecture.id, deck.slides[0], voice=VOICE, language="vi", speech_rate=RATE)

    async def broken_exists(self: LocalStorageProvider, key: str) -> bool:
        raise _s3_error("SlowDown", "HeadObject")

    monkeypatch.setattr(LocalStorageProvider, "exists", broken_exists)

    response = await client.get(_audio_url(lecture.id), headers=user_headers)
    assert response.status_code == 503, response.text
    assert isinstance(response.json()["detail"], str) and response.json()["detail"].strip()


# --- Trả kết nối DB trước khi chờ kho và giới hạn số yêu cầu kho chạy cùng lúc ---


async def test_releases_db_connection_and_bounds_storage_concurrency(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    scripts = [f"Lời đọc số {i}" for i in range(1, 13)]
    lecture = await _lecture(db_session, normal_user, _deck(*scripts))

    in_tx: list[bool] = []
    in_flight = 0
    max_in_flight = 0
    orig_download = LocalStorageProvider.download_bytes

    async def slow_download(self: LocalStorageProvider, key: str) -> bytes:
        nonlocal in_flight, max_in_flight
        in_tx.append(db_session.in_transaction())
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        try:
            await asyncio.sleep(0.02)
            return await orig_download(self, key)
        finally:
            in_flight -= 1

    monkeypatch.setattr(LocalStorageProvider, "download_bytes", slow_download)

    response = await client.get(_audio_url(lecture.id), headers=user_headers)
    assert response.status_code == 200, response.text
    assert in_tx and all(flag is False for flag in in_tx)
    assert 1 <= max_in_flight <= narration.AUDIO_LOOKUP_CONCURRENCY


# --- Bài của người khác trả 404 như get_owned_lecture ---


async def test_other_user_and_admin_get_404(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    admin_headers: dict[str, str],
):
    lecture = await _lecture(db_session, normal_user, _deck("Một"))
    stranger = User(
        email=f"{uuid4()}@example.com",
        hashed_password="not-a-real-hash",
        role=UserRole.USER,
        credit_balance=30,
    )
    db_session.add(stranger)
    await db_session.commit()

    for headers in (auth_headers(stranger), admin_headers):
        response = await client.get(_audio_url(lecture.id), headers=headers)
        assert response.status_code == 404, response.text


# --- Nghe thử xong gọi lại thấy giọng ngay ---


async def test_preview_then_get_scene_audio_shows_voice_immediately(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    deck_dict = _deck("Quang hợp cần ánh sáng mặt trời. Cây xanh tạo ra khí oxy.", "Slide hai.")
    lecture = await _lecture(db_session, normal_user, deck_dict)
    tts_calls: list[str] = []

    async def synthesize(self: TTSService, *, text: str, **_opts: Any) -> Speech:
        tts_calls.append(text)
        return Speech(WAV_4S, "wav", CAPTIONS)

    monkeypatch.setattr(TTSService, "synthesize", synthesize)

    # Trước khi nghe thử: cả hai slide đều null
    before = await client.get(
        _audio_url(lecture.id, voice="vi-male-1", speech_rate=1.1), headers=user_headers
    )
    assert before.status_code == 200
    assert all(scene["audio_url"] is None for scene in before.json()["scenes"])

    # Nghe thử slide 1
    preview_res = await client.post(
        f"{LECTURES}/{lecture.id}/narration/preview",
        headers=user_headers,
        json={"slide_id": "s1", "voice": "vi-male-1", "speech_rate": 1.1},
    )
    assert preview_res.status_code == 200, preview_res.text
    preview_key = signed_key(preview_res.json()["audio_url"])
    assert len(tts_calls) == 1

    # Gọi lại GET /narration/audio với cùng voice và speech_rate: thấy ngay giọng s1, không gọi TTS
    after = await client.get(
        _audio_url(lecture.id, voice="vi-male-1", speech_rate=1.1), headers=user_headers
    )
    assert after.status_code == 200, after.text
    scenes = after.json()["scenes"]
    assert signed_key(scenes[0]["audio_url"]) == preview_key
    assert scenes[0]["duration_sec"] == pytest.approx(4.0, abs=0.1)
    assert scenes[0]["captions"] == [c.model_dump(mode="json") for c in CAPTIONS]
    assert scenes[1]["audio_url"] is None
    assert len(tts_calls) == 1
