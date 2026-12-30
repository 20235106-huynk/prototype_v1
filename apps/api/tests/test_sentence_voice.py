"""Giọng đọc theo từng câu: chỉ đọc câu còn thiếu, đọc lại một câu, nối thành cả slide."""

import base64
import io
import wave
from array import array
from typing import Any
from uuid import UUID

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.runpod import RunpodQueueClient
from app.core.storage import get_private_storage
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures.duplicate import _copy_slides
from app.domains.lectures.models import Lecture, LectureStatus
from app.domains.lectures.narration import voice_slide
from app.domains.lectures.schemas import RenderOptions
from app.domains.lectures.source import (
    audio_hash,
    narration_source_hash,
    scene_audio_hash,
    slide_sentences,
    video_input_hash,
)
from app.media.slide_spec import Caption, SlideDeckSpec, SlideSpec
from app.media.wav import cut_sentences, join_sentences
from tests.conftest import signed_key

LECTURES = "/api/v1/lectures"
RATE = 8000
VOICE = {"voice": "vi-female-1", "language": "vi", "speech_rate": 1.0}
A = "Quang hợp diễn ra trong lục lạp của tế bào lá."
B = "Ánh sáng được sắc tố diệp lục hấp thụ rất nhanh."
C = "Kết quả là cây tạo ra đường và giải phóng khí oxy."
NEW_B = "Diệp lục hấp thụ ánh sáng đỏ và ánh sáng xanh lam."


def _wav(levels: list[tuple[int, float]]) -> bytes:
    """WAV gồm các đoạn có mức âm cố định: (mức, số giây)."""
    samples = array("h")
    for level, seconds in levels:
        samples.extend([level] * round(seconds * RATE))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(samples.tobytes())
    return buffer.getvalue()


def _levels(data: bytes) -> list[int]:
    """Các mức âm theo thứ tự nghe được, bỏ khoảng lặng."""
    with wave.open(io.BytesIO(data), "rb") as wav:
        samples = array("h", wav.readframes(wav.getnframes()))
    heard: list[int] = []
    for sample in samples:
        if sample and (not heard or heard[-1] != sample):
            heard.append(sample)
    return heard


class FakeWorker:
    """Worker TTS giả. Mỗi câu nó đọc có một mức âm riêng, nên biết được câu nào nằm trong file."""

    def __init__(self) -> None:
        self.jobs: list[list[str]] = []
        self.level_of: dict[str, list[int]] = {}
        self.with_segments = True
        self._next = 1000

    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        sentences = payload["sentences"]
        self.jobs.append(sentences)
        parts: list[tuple[int, float]] = []
        segments = []
        cursor = 0.0
        for index, sentence in enumerate(sentences):
            if index:
                parts.append((0, 0.5))
                cursor += 0.5
            self._next += 100
            self.level_of.setdefault(sentence, []).append(self._next)
            parts.append((self._next, 1.0))
            segments.append({"start": cursor, "end": cursor + 1.0})
            cursor += 1.0
        output: dict[str, Any] = {
            "audio_base64": base64.b64encode(_wav(parts)).decode(),
            "format": "wav",
        }
        return output | ({"segments": segments} if self.with_segments else {})


@pytest.fixture
def worker(monkeypatch: pytest.MonkeyPatch) -> FakeWorker:
    fake = FakeWorker()

    async def run(self: RunpodQueueClient, payload: dict, **_options: Any) -> dict:
        return await fake.run(payload)

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", "runpod_queue")
    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", run)
    return fake


def _deck(*scripts: str) -> SlideDeckSpec:
    deck = SlideDeckSpec(
        deck_title="Quang hợp",
        slides=[
            SlideSpec(slide_id=f"s{i}", slide_number=i, title=f"Ý {i}", narration_script=script)
            for i, script in enumerate(scripts, start=1)
        ],
    )
    for slide in deck.slides:
        slide.narration_source_hash = narration_source_hash(slide)
    return deck


class Teacher:
    """Các thao tác của giáo viên trên một bài giảng."""

    def __init__(self, client: httpx.AsyncClient, db: AsyncSession, headers: dict, lecture: Lecture):
        self.client, self.db, self.headers, self.lecture = client, db, headers, lecture

    async def listen(self, sentence: str | None = None, **body: Any) -> httpx.Response:
        target = {"sentence": sentence} if sentence is not None else {}
        return await self.client.post(
            f"{LECTURES}/{self.lecture.id}/narration/preview",
            headers=self.headers,
            json={"slide_id": "s1"} | target | body,
        )

    async def hear(self, sentence: str | None = None, **body: Any) -> list[int]:
        """Nghe và trả các mức âm trong file nhận được."""
        response = await self.listen(sentence, **body)
        assert response.status_code == 200, response.text
        key = signed_key(response.json()["audio_url"])
        return _levels(await get_private_storage().download_bytes(key))

    async def scene(self) -> dict[str, Any]:
        response = await self.client.get(
            f"{LECTURES}/{self.lecture.id}/narration/audio", headers=self.headers
        )
        assert response.status_code == 200, response.text
        return response.json()["scenes"][0]

    async def write(self, script: str) -> None:
        """Sửa lời đọc qua đúng API lưu slide."""
        await self.db.refresh(self.lecture)
        slides = [
            {"slide_id": slide["slide_id"], "title": slide["title"], "narration_script": script}
            for slide in self.lecture.deck_json["slides"]
        ]
        response = await self.client.patch(
            f"{LECTURES}/{self.lecture.id}/deck",
            headers=self.headers,
            json={
                "content_version": self.lecture.content_version,
                "deck_title": "Quang hợp",
                "slides": slides,
            },
        )
        assert response.status_code == 200, response.text

    async def deck(self) -> SlideDeckSpec:
        await self.db.refresh(self.lecture)
        return SlideDeckSpec.model_validate(self.lecture.deck_json)


@pytest.fixture
async def teacher(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
) -> Teacher:
    lecture = Lecture(
        user_id=normal_user.id,
        title="Quang hợp",
        deck_json=_deck(f"{A} {B} {C}").model_dump(mode="json"),
        status=LectureStatus.SLIDES_READY,
    )
    db_session.add(lecture)
    await db_session.commit()
    return Teacher(client, db_session, user_headers, lecture)


# --- Cắt và nối WAV ---


async def test_cut_then_join_keeps_every_sentence_in_order():
    data = _wav([(1000, 1.0), (0, 0.5), (2000, 0.8)])
    captions = [Caption(text=A, start=0.0, end=1.0), Caption(text=B, start=1.5, end=2.3)]

    pieces = cut_sentences(data, captions, 2)

    assert [_levels(piece) for piece in pieces] == [[1000], [2000]]
    joined, spans = await join_sentences(pieces, pause_sec=0.5)
    assert _levels(joined) == [1000, 2000]
    # Phần im lặng cắt kèm theo câu được tính vào khoảng nghỉ, nên tổng độ dài không tăng.
    assert spans[-1][1] == pytest.approx(2.3, abs=0.01)
    assert spans[0][1] <= spans[1][0]


@pytest.mark.parametrize(
    "captions",
    [
        None,
        [Caption(text=A, start=0.0, end=1.0)],
        [Caption(text=A, start=0.0, end=1.0), Caption(text=B, start=1.5, end=9.0)],
        [Caption(text=A, start=0.0, end=1.0), Caption(text=B, start=1.5, end=1.51)],
    ],
    ids=["none", "too-few", "past-the-end", "too-short"],
)
def test_bad_times_are_never_used_to_cut(captions: list[Caption] | None):
    assert cut_sentences(_wav([(1000, 1.0), (0, 0.5), (2000, 0.8)]), captions, 2) is None


# --- Nghe từng câu và cả cảnh ---


async def test_editing_one_sentence_reads_only_that_sentence(
    teacher: Teacher, worker: FakeWorker, normal_user: User
):
    first = await teacher.hear()
    assert worker.jobs == [[A, B, C]]

    await teacher.write(f"{A} {NEW_B} {C}")
    scene = await teacher.scene()
    assert scene["audio_url"] is None
    assert [(s["text"], s["audio_url"] is not None) for s in scene["sentences"]] == [
        (A, True),
        (NEW_B, False),
        (C, True),
    ]

    second = await teacher.hear()

    assert worker.jobs == [[A, B, C], [NEW_B]]
    assert second == [first[0], worker.level_of[NEW_B][0], first[2]]
    assert normal_user.daily_preview_count == 2
    scene = await teacher.scene()
    assert [caption["text"] for caption in scene["captions"]] == [A, NEW_B, C]
    assert all(s["audio_url"] == scene["audio_url"] for s in scene["sentences"])


async def test_whole_scene_from_heard_sentences_is_free(
    teacher: Teacher, worker: FakeWorker, normal_user: User
):
    heard = [(await teacher.hear(sentence))[0] for sentence in (A, B, C)]
    assert worker.jobs == [[A], [B], [C]]
    assert normal_user.daily_preview_count == 3

    assert await teacher.hear() == heard
    assert await teacher.hear(B) == [heard[1]]

    assert len(worker.jobs) == 3
    assert normal_user.daily_preview_count == 3


async def test_one_press_costs_one_credit_however_many_sentences(
    teacher: Teacher,
    worker: FakeWorker,
    db_session: AsyncSession,
    normal_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", 0)

    await teacher.hear(A, expected_cost=1)
    await teacher.hear(expected_cost=1)  # đọc hai câu còn lại

    assert worker.jobs == [[A], [B, C]]
    amounts = await db_session.scalars(
        select(CreditTransaction.amount).where(CreditTransaction.user_id == normal_user.id)
    )
    assert list(amounts) == [-1, -1]


# --- Đọc lại một câu ---


async def test_rereading_a_sentence_changes_only_that_sentence(
    teacher: Teacher, worker: FakeWorker, normal_user: User
):
    first = await teacher.hear()
    version = teacher.lecture.content_version

    [again] = await teacher.hear(B, reread=True)

    assert worker.jobs == [[A, B, C], [B]]
    assert again != first[1]
    assert await teacher.hear() == [first[0], again, first[2]]
    assert await teacher.hear(B) == [again]
    assert len(worker.jobs) == 2
    assert normal_user.daily_preview_count == 2
    await teacher.deck()
    assert teacher.lecture.content_version == version

    [third] = await teacher.hear(B, reread=True)
    assert third not in (first[1], again)
    assert await teacher.hear() == [first[0], third, first[2]]


async def test_reread_sentence_survives_edits_and_reaches_the_video(
    teacher: Teacher, worker: FakeWorker
):
    first = await teacher.hear()
    [again] = await teacher.hear(B, reread=True)

    await teacher.write(f"{A} {B}")
    deck = await teacher.deck()
    spoken = await voice_slide(teacher.lecture.id, deck.slides[0], **VOICE)

    assert _levels(spoken.data) == [first[0], again]
    assert [caption.text for caption in spoken.captions] == [A, B]
    assert len(worker.jobs) == 2


async def test_only_sentence_of_a_slide_can_be_reread(teacher: Teacher, worker: FakeWorker):
    await teacher.write(A)
    first = await teacher.hear()
    again = await teacher.hear(A, reread=True)

    assert again != first
    assert await teacher.hear() == again
    assert worker.jobs == [[A], [A]]


async def test_failed_reread_changes_nothing(
    teacher: Teacher, worker: FakeWorker, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    first = await teacher.hear()

    async def fail(self: RunpodQueueClient, payload: dict, **_options: Any) -> dict:
        raise httpx.ConnectError("GPU is down")

    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", fail)
    assert (await teacher.listen(B, reread=True)).status_code == 503

    assert await teacher.hear() == first
    assert (await teacher.deck()).slides[0].voice_takes == {}
    await teacher.db.refresh(normal_user)
    assert normal_user.daily_preview_count == 1


def test_reread_marks_the_video_as_outdated_only_for_its_voice():
    deck = _deck(f"{A} {B}")
    slide, options = deck.slides[0], RenderOptions()
    before = (scene_audio_hash(slide, **VOICE), video_input_hash(deck, options, "vi"))
    assert before[0] == audio_hash(slide.narration_script, **VOICE)

    slide.voice_takes = {audio_hash(B, **VOICE | {"voice": "vi-male-1"}): 1}
    assert (scene_audio_hash(slide, **VOICE), video_input_hash(deck, options, "vi")) == before

    slide.voice_takes = {audio_hash(B, **VOICE): 1}
    after = (scene_audio_hash(slide, **VOICE), video_input_hash(deck, options, "vi"))
    assert after[0] != before[0]
    assert after[1] != before[1]


async def test_copied_lecture_starts_without_rereads():
    deck = _deck(f"{A} {B}")
    deck.slides[0].voice_takes = {audio_hash(B, **VOICE): 2}
    await _copy_slides(deck, UUID(int=1))
    assert deck.slides[0].voice_takes == {}


# --- Trường hợp ngoài lề ---


async def test_repeated_sentence_is_read_once(teacher: Teacher, worker: FakeWorker):
    await teacher.write(f"{A} {B} {A}")
    await teacher.hear(B)
    a = await teacher.hear()

    assert worker.jobs == [[B], [A]]
    assert a[0] == a[2]


async def test_worker_without_times_still_serves_the_scene_and_single_sentences(
    teacher: Teacher, worker: FakeWorker
):
    """Worker bản cũ: lần đầu chỉ có bản cả slide, nhưng nghe từng câu vẫn chạy."""
    worker.with_segments = False
    await teacher.hear()
    scene = await teacher.scene()
    assert scene["audio_url"] is not None
    assert [s["audio_url"] for s in scene["sentences"]] == [None, None, None]

    await teacher.hear(B)
    await teacher.write(f"{B} {C} {A}")
    await teacher.hear()
    # Gửi hai câu còn thiếu trong một lần, không cắt được thì đọc rời từng câu.
    assert worker.jobs[1:] == [[B], [C, A], [C], [A]]


async def test_sentence_is_found_despite_line_breaks(teacher: Teacher, worker: FakeWorker):
    """Câu ngắn ở dòng trên được ghép với dòng dưới; web gửi lại với một dấu cách."""
    await teacher.write(f"Chào các em!\n{A}")
    assert (await teacher.listen(f"Chào  các em! {A}")).status_code == 200
    assert worker.jobs == [[f"Chào các em! {A}"]]


async def test_sentence_no_longer_in_the_script_is_refused(teacher: Teacher, worker: FakeWorker):
    response = await teacher.listen(NEW_B)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "sentence_not_found"
    assert worker.jobs == []


@pytest.mark.parametrize(
    "body",
    [
        {"reread": True},
        {"sentence": A, "trial": {"term": "lá", "reading": "la"}},
        {"sentence": ""},
    ],
    ids=["reread-without-sentence", "sentence-and-trial", "empty"],
)
async def test_bad_requests_are_refused(teacher: Teacher, worker: FakeWorker, body: dict):
    assert (await teacher.listen(**body)).status_code == 422
    assert worker.jobs == []


def test_llm_never_sees_voice_takes():
    assert "voice_takes" not in str(SlideDeckSpec.model_json_schema())


def test_sentences_match_what_the_reader_gets():
    assert slide_sentences(_deck(f"{A} {B}").slides[0], "vi") == [A, B]
