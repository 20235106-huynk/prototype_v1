"""Phụ đề theo từng câu: tách câu, gửi TTS, ghép mốc và lưu cạnh âm thanh (PR-AI-04)."""

import base64
import hashlib
import json
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import pytest
from botocore.exceptions import ClientError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.runpod import RunpodQueueClient
from app.core.storage import LocalStorageProvider, get_private_storage
from app.domains.auth.models import User
from app.domains.lectures.models import Lecture, LectureStatus
from app.domains.lectures.narration import voice_slide
from app.media import TTSService
from app.media.captions import pair_captions, sentences_for_tts, split_sentences
from app.media.slide_spec import Caption, SlideDeckSpec, SlideSpec
from app.media.tts import Speech

LIGHT = "**Quang hợp** cần ánh sáng mặt trời."
FAST = "Khi x >= 5 thì phản ứng diễn ra nhanh hơn."
SCRIPT = f"{LIGHT} {FAST}"
SENT = ["Quang hợp cần ánh sáng mặt trời.", "Khi x ≥ 5 thì phản ứng diễn ra nhanh hơn."]
SEGMENTS = [{"start": 0.0, "end": 2.4}, {"start": 2.9, "end": 5.6}]
CAPTIONS = [Caption(text=LIGHT, start=0.0, end=2.4), Caption(text=FAST, start=2.9, end=5.6)]
WAV = TTSService._build_mock_wav(duration_sec=6.0)
VOICE = {"voice": "vi-male-1", "language": "vi", "speech_rate": 1.0}


# --- Tách câu ---


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        (SCRIPT, [LIGHT, FAST]),
        # Chữ viết tắt, số thập phân và số thứ tự không phải chỗ hết câu.
        (
            "TP. Hồ Chí Minh có rất nhiều cây xanh. GS. Nguyễn Văn An nghiên cứu về quang hợp.",
            [
                "TP. Hồ Chí Minh có rất nhiều cây xanh.",
                "GS. Nguyễn Văn An nghiên cứu về quang hợp.",
            ],
        ),
        (
            "1. Lá cây hấp thụ ánh sáng mặt trời.\n2. Rễ cây hút nước và muối khoáng từ đất.",
            ["1. Lá cây hấp thụ ánh sáng mặt trời.", "2. Rễ cây hút nước và muối khoáng từ đất."],
        ),
        ("Số pi xấp xỉ 3.14 và được dùng rất nhiều.", ["Số pi xấp xỉ 3.14 và được dùng rất nhiều."]),
        # VieNeu dễ đọc sai câu quá ngắn: ghép với câu sau, câu cuối thì ghép với câu trước.
        (
            "Chào các em! Hôm nay chúng ta học về quang hợp ở thực vật.",
            ["Chào các em! Hôm nay chúng ta học về quang hợp ở thực vật."],
        ),
        (
            "Vì sao lá cây lại có màu xanh như vậy? Em nào biết?",
            ["Vì sao lá cây lại có màu xanh như vậy? Em nào biết?"],
        ),
        ("Một. Hai. Ba.", ["Một. Hai. Ba."]),
        ("Lời đọc không có dấu chấm", ["Lời đọc không có dấu chấm"]),
        ("  \n ", []),
    ],
)
def test_split_sentences(script: str, expected: list[str]):
    assert [" ".join(sentence.split()) for sentence in split_sentences(script)] == expected


@pytest.mark.parametrize(
    "script",
    [
        SCRIPT,
        "Dòng một dài hơn ba mươi ký tự nhé\n\nDòng hai cũng dài hơn ba mươi ký tự… Hết!",
        "Có đúng không?! Đúng rồi. Ta xét tiếp trường hợp x = 2.5 trong bài toán này. Xong.",
    ],
)
def test_no_word_is_lost(script: str):
    assert " ".join(split_sentences(script)).split() == script.split()


def test_long_run_of_marks_does_not_hang():
    start = time.perf_counter()
    assert split_sentences("!" * 50_000 + "x") == ["!" * 50_000 + "x"]
    assert time.perf_counter() - start < 1


def test_sentences_keep_the_original_words_for_display():
    assert sentences_for_tts(SCRIPT, "vi") == [(LIGHT, SENT[0]), (FAST, SENT[1])]
    assert sentences_for_tts(FAST, "en") == [(FAST, FAST)]
    assert sentences_for_tts("  ", "vi") == []


def test_marks_around_two_sentences_are_read_in_one_go():
    """Tách ra thì mỗi câu còn một nửa cặp dấu, máy đọc sẽ đọc thành tiếng."""
    script = "**Lá cây hấp thụ ánh sáng mặt trời. Rễ cây hút nước và muối khoáng.**"
    assert sentences_for_tts(script, "vi") == [(script, script.strip("*"))]


# --- Ghép mốc thời gian ---


def test_pair_captions():
    assert pair_captions([LIGHT, FAST], SEGMENTS) == CAPTIONS


def test_silent_sentence_has_no_caption():
    segments = [{"start": 0.0, "end": 2.4}, {"start": 2.4, "end": 2.4}, {"start": 2.9, "end": 5.6}]
    assert pair_captions([LIGHT, "…", FAST], segments) == CAPTIONS


@pytest.mark.parametrize(
    "segments",
    [
        None,
        "abc",
        {},
        [],
        SEGMENTS[:1],
        [*SEGMENTS, {"start": 6.0, "end": 7.0}],
        [SEGMENTS[0], None],
        [SEGMENTS[0], {"start": 2.9}],
        [SEGMENTS[0], {"start": "2.9", "end": "x"}],
        [SEGMENTS[0], {"start": 2.9, "end": float("nan")}],
        [SEGMENTS[0], {"start": 2.9, "end": float("inf")}],
        [SEGMENTS[0], {"start": 2.9, "end": 2.0}],
        [SEGMENTS[0], {"start": 1.0, "end": 5.6}],
        [{"start": -1.0, "end": 2.4}, SEGMENTS[1]],
    ],
)
def test_bad_times_are_ignored(segments: Any):
    assert pair_captions([LIGHT, FAST], segments) is None


# --- Gửi TTS ---


@pytest.fixture
def runpod_job(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Worker giả: "sent" là job nhận được, "extra" là phần trả thêm ngoài âm thanh."""
    job: dict[str, Any] = {"sent": None, "extra": {"segments": SEGMENTS}}

    async def run(self: RunpodQueueClient, payload: dict, **_options: Any) -> dict:
        job["sent"] = payload
        return {"audio_base64": base64.b64encode(WAV).decode(), "format": "wav"} | job["extra"]

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", "runpod_queue")
    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", run)
    return job


async def test_runpod_gets_text_and_sentences(runpod_job: dict[str, Any]):
    speech = await TTSService().synthesize(text=SCRIPT, voice="vi-male-1", speech_rate=1.1)

    assert speech == Speech(WAV, "wav", CAPTIONS)
    assert runpod_job["sent"] == {
        "text": " ".join(SENT),  # worker bản cũ chỉ biết trường này
        "sentences": SENT,
        "voice": "vi-male-1",
        "language": "vi",
        "speed": 1.1,
        "format": "wav",
    }


@pytest.mark.parametrize("extra", [{}, {"segments": None}, {"segments": SEGMENTS[:1]}])
async def test_audio_is_kept_without_times(runpod_job: dict[str, Any], extra: dict):
    """Worker bản cũ hoặc mốc hỏng: vẫn dùng được âm thanh đã trả tiền."""
    runpod_job["extra"] = extra
    assert await TTSService().synthesize(text=SCRIPT) == Speech(WAV, "wav", None)


async def test_mock_voice_splits_its_time_between_sentences():
    """Chế độ giả lập cũng có mốc, để thử được phần nghe từng câu trên máy lập trình."""
    captions = (await TTSService().synthesize(text=SCRIPT, fallback_duration_sec=6.0)).captions

    assert [caption.text for caption in captions] == [LIGHT, FAST]
    assert captions[0].start == 0.0
    assert captions[0].end == captions[1].start
    assert captions[1].end == pytest.approx(6.0)
    assert (await TTSService().synthesize(text=LIGHT)).captions is None


# --- Lưu cạnh âm thanh ---


@pytest.fixture
def readings(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Các đoạn đã gọi TTS; mỗi lần đọc đều có mốc thời gian."""
    texts: list[str] = []

    async def synthesize(self: TTSService, *, text: str, **_options: Any) -> Speech:
        texts.append(text)
        return Speech(WAV, "wav", CAPTIONS)

    monkeypatch.setattr(TTSService, "synthesize", synthesize)
    return texts


def _slide() -> SlideSpec:
    return SlideSpec(slide_id="s1", slide_number=1, title="Ý 1", narration_script=SCRIPT)


def _captions_file(slide: SlideSpec) -> Path:
    return get_private_storage().root / slide.audio_key.replace(".wav", ".captions.json")


async def test_captions_are_saved_before_the_audio(
    readings: list[str], monkeypatch: pytest.MonkeyPatch
):
    """Âm thanh có rồi thì không đọc lại, nên lưu sau mà bị ngắt giữa chừng là mất phụ đề."""
    saved: list[str] = []
    upload = LocalStorageProvider.upload_bytes

    async def watched(self: LocalStorageProvider, key: str, *args: Any, **options: Any) -> str:
        saved.append(key)
        return await upload(self, key, *args, **options)

    monkeypatch.setattr(LocalStorageProvider, "upload_bytes", watched)
    slide = _slide()

    first = await voice_slide(uuid4(), slide, **VOICE)

    base = slide.audio_key.removesuffix(".wav")
    # Bản cả slide lưu sau cùng, sau bản của từng câu.
    assert saved[-2:] == [f"{base}.captions.json", f"{base}.wav"]
    for key in (key for key in saved if key.endswith(".wav")):
        assert saved.index(key.replace(".wav", ".captions.json")) < saved.index(key)
    assert first.captions == CAPTIONS
    stored = json.loads(_captions_file(slide).read_text())
    assert stored["audio_sha256"] == hashlib.sha256(WAV).hexdigest()


async def test_stored_audio_comes_back_with_captions(readings: list[str]):
    lecture_id = uuid4()
    first = await voice_slide(lecture_id, _slide(), **VOICE)
    again = await voice_slide(lecture_id, _slide(), **VOICE)

    assert again == first
    assert (again.captions, readings) == (CAPTIONS, [SCRIPT])


@pytest.mark.parametrize(
    "content",
    [
        None,
        b"not json",
        b"[]",
        b"{}",
        json.dumps({"audio_sha256": "khac", "captions": []}).encode(),
        json.dumps(
            {"audio_sha256": hashlib.sha256(WAV).hexdigest(), "captions": [{"text": 1}]}
        ).encode(),
    ],
    ids=["missing", "not-json", "list", "empty", "other-audio", "bad-caption"],
)
async def test_bad_captions_file_never_costs_a_reading(readings: list[str], content: bytes | None):
    lecture_id, slide = uuid4(), _slide()
    await voice_slide(lecture_id, slide, **VOICE)
    if content is None:
        _captions_file(slide).unlink()
    else:
        _captions_file(slide).write_bytes(content)

    again = await voice_slide(lecture_id, _slide(), **VOICE)

    assert (again.data, again.captions) == (WAV, None)
    assert readings == [SCRIPT]


@pytest.mark.parametrize("action", ["upload_bytes", "download_bytes"])
async def test_storage_error_on_captions_keeps_the_audio(
    readings: list[str], monkeypatch: pytest.MonkeyPatch, action: str
):
    original = getattr(LocalStorageProvider, action)

    async def refuse(self: LocalStorageProvider, key: str, *args: Any, **options: Any) -> Any:
        if key.endswith(".captions.json"):
            raise ClientError({"Error": {"Code": "SlowDown"}}, action)
        return await original(self, key, *args, **options)

    monkeypatch.setattr(LocalStorageProvider, action, refuse)
    lecture_id = uuid4()

    first = await voice_slide(lecture_id, _slide(), **VOICE)
    again = await voice_slide(lecture_id, _slide(), **VOICE)

    assert first.captions == CAPTIONS
    assert (again.data, again.captions) == (WAV, None)
    assert readings == [SCRIPT]


async def test_preview_keeps_captions_for_the_video(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    readings: list[str],
):
    """Video dùng lại âm thanh nghe thử, nên nghe thử cũng phải lưu mốc."""
    deck = SlideDeckSpec(deck_title="Quang hợp", slides=[_slide()])
    lecture = Lecture(
        user_id=normal_user.id,
        title="Quang hợp",
        deck_json=deck.model_dump(mode="json"),
        status=LectureStatus.SLIDES_READY,
    )
    db_session.add(lecture)
    await db_session.commit()

    response = await client.post(
        f"/api/v1/lectures/{lecture.id}/narration/preview",
        headers=user_headers,
        json={"slide_id": "s1", "voice": "vi-male-1", "speech_rate": 1.0},
    )

    assert response.status_code == 200, response.text
    spoken = await voice_slide(lecture.id, _slide(), **VOICE)
    assert (spoken.captions, readings) == (CAPTIONS, [SCRIPT])


def test_llm_never_sees_captions():
    assert "captions" not in json.dumps(SlideDeckSpec.model_json_schema())
