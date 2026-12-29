"""Lời đọc, nghe thử và dựng video (PR-PIPE-05, PR-FLOW-06, PR-FLOW-07)."""

import asyncio
import json
from collections.abc import AsyncGenerator
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import httpx
import pytest
from botocore.exceptions import (
    ClientError,
    ConnectTimeoutError,
    EndpointConnectionError,
    ReadTimeoutError,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.database import get_db
from app.core.storage import LocalStorageProvider, get_private_storage
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import narration, runs
from app.domains.lectures.composer import UNREADABLE_MARKS, LectureComposer
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.narration import slides_to_narrate, voice_slide
from app.domains.lectures.source import narration_source_hash
from app.main import app
from app.media import RemotionClient, SlideDeckSpec, TTSService
from app.media.slide_spec import Caption
from app.media.tts import Speech
from app.workers import common
from app.workers.runs import narration as narration_worker
from app.workers.runs import video as video_worker
from tests.conftest import auth_headers, needs_ffmpeg, signed_key

Sessions = async_sessionmaker[AsyncSession]
LECTURES = "/api/v1/lectures"
VIDEO = {"voice": "vi-male-1", "speech_rate": 1.1}


@pytest.fixture(autouse=True)
def queue(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Thay cho Redis: tên các việc được đưa vào hàng đợi."""
    jobs: list[str] = []

    class Pool:
        async def enqueue_job(self, name: str, *_args: Any, **_options: Any) -> None:
            jobs.append(name)

    async def get_pool() -> Pool:
        return Pool()

    async def publish(*_args: Any) -> None:
        pass

    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    monkeypatch.setattr(common, "publish_lecture_event", publish)
    return jobs


@pytest.fixture
def sessions(monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions) -> Sessions:
    for module in (common, narration_worker, video_worker):
        monkeypatch.setattr(module, "AsyncSessionLocal", real_sessions)
    return real_sessions


@pytest.fixture
def spoken(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Các đoạn đã gọi TTS."""
    texts: list[str] = []
    original = TTSService.synthesize

    async def synthesize(self: TTSService, *, text: str, **options: Any) -> tuple[bytes, str]:
        texts.append(text)
        return await original(self, text=text, **options)

    monkeypatch.setattr(TTSService, "synthesize", synthesize)
    return texts


@pytest.fixture
def rendered(monkeypatch: pytest.MonkeyPatch) -> list[SlideDeckSpec]:
    """Thay cho renderer: các bộ slide đã nhận để dựng."""
    decks: list[SlideDeckSpec] = []

    async def render(self: RemotionClient, deck: SlideDeckSpec, render_options: dict) -> bytes:
        decks.append(deck.model_copy(deep=True))
        return b"mp4 %d" % len(decks)

    monkeypatch.setattr(RemotionClient, "render_video", render)
    return decks


def _deck(*scripts: str) -> dict:
    slides = [
        {"slide_id": f"s{i}", "slide_number": i, "title": f"Ý {i}", "narration_script": script}
        for i, script in enumerate(scripts, start=1)
    ]
    deck = SlideDeckSpec.model_validate({"deck_title": "Quang hợp", "slides": slides})
    for slide in deck.slides:
        if slide.narration_script:
            slide.narration_source_hash = narration_source_hash(slide)
    return deck.model_dump(mode="json")


async def _lecture(db: AsyncSession, user: User, deck: dict) -> Lecture:
    lecture = Lecture(
        user_id=user.id, title="Quang hợp", deck_json=deck, status=LectureStatus.SLIDES_READY
    )
    db.add(lecture)
    await db.commit()
    return lecture


async def _start(
    sessions: Sessions, lecture: Lecture, kind: RunKind, run_input: dict
) -> LectureJob:
    async with sessions() as db:
        return await runs.start_run(db, lecture_id=lecture.id, kind=kind, run_input=run_input)


async def _get[T](sessions: Sessions, item: T) -> T:
    async with sessions() as db:
        return await db.get_one(type(item), item.id)


# --- Lời đọc ---


def test_teacher_words_are_replaced_only_on_request():
    deck = SlideDeckSpec.model_validate(_deck("Một", "Hai", "", "Bốn"))
    for slide in deck.slides[:2]:
        slide.title = "Đã đổi"
    deck.slides[0].narration_edited = True

    assert [s.slide_id for s in slides_to_narrate(deck, set())] == ["s2", "s3"]
    assert [s.slide_id for s in slides_to_narrate(deck, {"s1"})] == ["s1", "s2", "s3"]


async def test_narration_run_fills_only_missing_slides(sessions: Sessions, committed_user: User):
    async with sessions() as db:
        lecture = await _lecture(db, committed_user, _deck("Lời cũ", "", ""))
    job = await _start(sessions, lecture, RunKind.NARRATION, {})

    assert await narration_worker.run_narration({}, str(job.id)) == "completed"

    saved = SlideDeckSpec.model_validate((await _get(sessions, lecture)).deck_json)
    assert [s.narration_script for s in saved.slides] == ["Lời cũ", "Ý 2.", "Ý 3."]
    assert all(s.narration_source_hash == narration_source_hash(s) for s in saved.slides)


async def test_one_failed_slide_keeps_the_others(
    sessions: Sessions, committed_user: User, monkeypatch: pytest.MonkeyPatch
):
    async def write(self: LectureComposer, *, slide: Any, **_options: Any) -> str:
        if slide.slide_id == "s2":
            raise ValueError("bad answer")
        return "Lời mới"

    monkeypatch.setattr(LectureComposer, "write_narration", write)
    async with sessions() as db:
        lecture = await _lecture(db, committed_user, _deck("", "", ""))
    job = await _start(sessions, lecture, RunKind.NARRATION, {})

    assert await narration_worker.run_narration({}, str(job.id)) == "completed"

    deck = (await _get(sessions, lecture)).deck_json
    assert [s["narration_script"] for s in deck["slides"]] == ["Lời mới", "", "Lời mới"]
    assert "1/3" in (await _get(sessions, job)).error_message


async def test_narration_with_symbols_is_written_again(monkeypatch: pytest.MonkeyPatch):
    answers = [r"Ta có \(x^2\) → y", "Ta có x bình phương, suy ra y."]

    async def create(**_options: Any) -> Any:
        content = json.dumps({"narration": answers.pop(0)})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
    composer = LectureComposer()
    composer._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    deck = SlideDeckSpec.model_validate(_deck("", ""))
    lecture = Lecture(title="Hàm số", language="vi")

    script = await composer.write_narration(lecture=lecture, deck=deck, slide=deck.slides[0])

    assert script == "Ta có x bình phương, suy ra y."


@pytest.mark.parametrize("text", [r"\frac{1}{2}", "$x$", "A → B", "**đậm**", "- ý một", "## Mục"])
def test_unreadable_marks(text: str):
    assert UNREADABLE_MARKS.search(text)


def test_readable_text_has_no_marks():
    assert not UNREADABLE_MARKS.search("Nhiệt độ là -5 độ, tăng 10% mỗi giờ.\nTa có 3 - 2 = 1.")


async def test_narration_endpoint(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    queue: list[str],
):
    lecture = await _lecture(db_session, normal_user, _deck("Một", "Hai"))
    url = f"{LECTURES}/{lecture.id}/narration"

    nothing = await client.post(url, headers=user_headers, json={})
    assert (nothing.status_code, nothing.json()["detail"]["code"]) == (409, "not_ready")

    body = {"overwrite_slide_ids": ["s1"]}
    accepted = await client.post(url, headers=user_headers, json=body)
    assert accepted.status_code == 202, accepted.text
    assert accepted.json()["job"]["credit_cost"] == 0
    assert queue == ["run_narration"]


async def test_narration_is_refused_when_the_price_changed(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    queue: list[str],
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_RUNS", 0)
    lecture = await _lecture(db_session, normal_user, _deck("Một", ""))
    url = f"{LECTURES}/{lecture.id}/narration"

    refused = await client.post(url, headers=user_headers, json={"expected_cost": 0})
    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "cost_changed")
    assert queue == []

    accepted = await client.post(url, headers=user_headers, json={"expected_cost": 1})
    assert accepted.json()["job"]["credit_cost"] == 1


# --- Nghe thử ---


async def test_preview_is_refused_when_the_price_changed(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    spoken: list[str],
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", 1)
    lecture = await _lecture(db_session, normal_user, _deck("Một", "Hai"))

    async def listen(slide_id: str, expected_cost: int) -> httpx.Response:
        return await client.post(
            f"{LECTURES}/{lecture.id}/narration/preview",
            headers=user_headers,
            json={"slide_id": slide_id, "expected_cost": expected_cost},
        )

    assert (await listen("s1", 0)).status_code == 200
    refused = await listen("s2", 0)
    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "cost_changed")
    assert (spoken, normal_user.credit_balance) == (["Một"], 30)
    # Nghe lại đoạn đã lưu luôn miễn phí nên không xét số credit gửi kèm.
    assert (await listen("s1", 1)).status_code == 200

    assert (await listen("s2", 1)).status_code == 200
    assert (spoken, normal_user.credit_balance) == (["Một", "Hai"], 29)


async def test_replaying_a_preview_is_free(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    spoken: list[str],
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", 1)
    lecture = await _lecture(db_session, normal_user, _deck("Một", "Hai", "", "Bốn"))

    async def listen(slide_id: str) -> httpx.Response:
        return await client.post(
            f"{LECTURES}/{lecture.id}/narration/preview",
            headers=user_headers,
            json={"slide_id": slide_id},
        )

    first, again = await listen("s1"), await listen("s1")
    assert first.status_code == 200, first.text
    assert signed_key(first.json()["audio_url"]) == signed_key(again.json()["audio_url"])
    assert (spoken, normal_user.daily_preview_count, normal_user.credit_balance) == (["Một"], 1, 30)

    assert (await listen("s2")).status_code == 200
    assert (spoken, normal_user.credit_balance) == (["Một", "Hai"], 29)

    normal_user.credit_balance = 0
    await db_session.commit()
    assert (await listen("s2")).status_code == 200
    assert (await listen("s4")).status_code == 402
    assert (spoken, normal_user.daily_preview_count) == (["Một", "Hai"], 2)
    empty = await listen("s3")
    assert empty.json()["detail"]["code"] == "narration_not_ready"


async def test_only_new_readings_count_towards_the_minute_limit(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    spoken: list[str],
):
    lecture = await _lecture(db_session, normal_user, _deck(*(f"Lời {n}" for n in range(1, 12))))

    async def listen(slide_id: str) -> int:
        url = f"{LECTURES}/{lecture.id}/narration/preview"
        body = {"slide_id": slide_id}
        return (await client.post(url, headers=user_headers, json=body)).status_code

    # Nghe lại nhiều lần không ăn vào 10 lượt đọc mới.
    assert [await listen("s1") for _ in range(12)] == [200] * 12
    assert [await listen(f"s{n}") for n in range(2, 11)] == [200] * 9

    assert await listen("s11") == 429
    assert (len(spoken), normal_user.daily_preview_count) == (10, 10)
    assert await listen("s1") == 200


@pytest.fixture
async def api(real_sessions: Sessions, committed_user: User) -> AsyncGenerator[httpx.AsyncClient]:
    """API với phiên DB thật, để các yêu cầu đồng thời khóa dòng của nhau."""

    async def real_db() -> AsyncGenerator[AsyncSession]:
        async with real_sessions() as session:
            yield session

    app.dependency_overrides[get_db] = real_db
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers=auth_headers(committed_user),
        ) as http:
            yield http
    finally:
        app.dependency_overrides.pop(get_db)


async def _charges(sessions: Sessions, user: User) -> tuple[int, int, list[int]]:
    """Số lượt nghe thử đã tính, số dư và các giao dịch credit."""
    async with sessions() as db:
        saved = await db.get_one(User, user.id)
        amounts = await db.scalars(
            select(CreditTransaction.amount).where(CreditTransaction.user_id == user.id)
        )
        return saved.daily_preview_count, saved.credit_balance, list(amounts)


@pytest.mark.parametrize(
    ("free_previews", "charges"),
    [
        pytest.param(1, (1, 30, []), id="last-free-preview"),
        pytest.param(0, (1, 29, [-1]), id="over-quota"),
    ],
)
async def test_simultaneous_previews_are_counted_once(
    api: httpx.AsyncClient,
    real_sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
    free_previews: int,
    charges: tuple[int, int, list[int]],
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", free_previews)
    async with real_sessions() as db:
        lecture = await _lecture(db, committed_user, _deck("Một"))
    both_reading = asyncio.Barrier(2)
    original = TTSService.synthesize

    async def synthesize(self: TTSService, **options: Any) -> tuple[bytes, str]:
        # Chỉ đọc xong khi cả hai yêu cầu đều đã thấy kho chưa có file.
        async with asyncio.timeout(10):
            await both_reading.wait()
        return await original(self, **options)

    monkeypatch.setattr(TTSService, "synthesize", synthesize)
    url = f"{LECTURES}/{lecture.id}/narration/preview"

    first, second = await asyncio.gather(
        *(api.post(url, json={"slide_id": "s1"}) for _ in range(2))
    )

    assert (first.status_code, second.status_code) == (200, 200), (first.text, second.text)
    keys = [signed_key(response.json()["audio_url"]) for response in (first, second)]
    assert keys[0] == keys[1]
    assert await _charges(real_sessions, committed_user) == charges


async def test_preview_is_not_charged_when_saving_fails(
    api: httpx.AsyncClient,
    real_sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", 0)
    async with real_sessions() as db:
        lecture = await _lecture(db, committed_user, _deck("Một"))
    url = f"{LECTURES}/{lecture.id}/narration/preview"

    async def broken(*_args: Any, **_options: Any) -> str:
        raise OSError("storage is down")

    with monkeypatch.context() as patch:
        patch.setattr(LocalStorageProvider, "upload_bytes", broken)
        assert (await api.post(url, json={"slide_id": "s1"})).status_code == 503
    assert await _charges(real_sessions, committed_user) == (0, 30, [])

    assert (await api.post(url, json={"slide_id": "s1"})).status_code == 200
    assert await _charges(real_sessions, committed_user) == (1, 29, [-1])


@pytest.mark.parametrize(
    ("free_previews", "expected_cost", "refused", "charges"),
    [(0, None, 402, (1, 0, [-1])), (1, 0, 409, (1, 1, []))],
    ids=["one-credit-left", "one-free-preview-left"],
)
async def test_simultaneous_previews_cannot_overspend(
    api: httpx.AsyncClient,
    real_sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
    free_previews: int,
    expected_cost: int | None,
    refused: int,
    charges: tuple[int, int, list[int]],
):
    """Chỉ còn đủ cho một lượt mà nghe hai đoạn khác nhau cùng lúc: chỉ một đoạn được lưu."""
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", free_previews)
    async with real_sessions() as db:
        (await db.get_one(User, committed_user.id)).credit_balance = 1
        lecture = await _lecture(db, committed_user, _deck("Một", "Hai"))
    both_reading = asyncio.Barrier(2)
    original = TTSService.synthesize

    async def synthesize(self: TTSService, **options: Any) -> tuple[bytes, str]:
        # Chỉ đọc xong khi cả hai yêu cầu đều đã qua bước kiểm tra credit đầu tiên.
        async with asyncio.timeout(10):
            await both_reading.wait()
        return await original(self, **options)

    monkeypatch.setattr(TTSService, "synthesize", synthesize)
    url = f"{LECTURES}/{lecture.id}/narration/preview"

    responses = await asyncio.gather(
        *(
            api.post(url, json={"slide_id": slide_id, "expected_cost": expected_cost})
            for slide_id in ("s1", "s2")
        )
    )

    assert sorted(r.status_code for r in responses) == [200, refused], [r.text for r in responses]
    paid = next(r for r in responses if r.status_code == 200)
    saved = [
        file
        for file in (get_private_storage().root / f"lectures/{lecture.id}/audio").iterdir()
        if file.suffix in (".wav", ".mp3")
    ]
    assert [file.name for file in saved] == [signed_key(paid.json()["audio_url"]).rsplit("/", 1)[-1]]
    assert await _charges(real_sessions, committed_user) == charges


def _s3_error(code: str) -> ClientError:
    return ClientError({"Error": {"Code": code}}, "GetObject")


@pytest.mark.parametrize("lookups_before_failure", [0, 2], ids=["first-lookup", "locked-lookup"])
@pytest.mark.parametrize(
    "error",
    [
        EndpointConnectionError(endpoint_url="http://s3"),
        ConnectTimeoutError(endpoint_url="http://s3"),
        ReadTimeoutError(endpoint_url="http://s3"),
        _s3_error("SlowDown"),
        _s3_error("AccessDenied"),
    ],
    ids=["endpoint", "connect-timeout", "read-timeout", "slow-down", "access-denied"],
)
async def test_preview_is_not_charged_when_storage_cannot_be_checked(
    api: httpx.AsyncClient,
    real_sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    lookups_before_failure: int,
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", 0)
    async with real_sessions() as db:
        lecture = await _lecture(db, committed_user, _deck("Một"))
    lookups = 0

    async def download(*_args: Any) -> bytes:
        nonlocal lookups
        lookups += 1  # mỗi lần tra kho hỏi hai đuôi file: wav rồi mp3
        raise _s3_error("NoSuchKey") if lookups <= lookups_before_failure else error

    monkeypatch.setattr(LocalStorageProvider, "download_bytes", download)

    response = await api.post(
        f"{LECTURES}/{lecture.id}/narration/preview", json={"slide_id": "s1"}
    )

    assert response.status_code == 503, response.text
    assert "không bị trừ credit" in response.json()["detail"]
    assert lookups == lookups_before_failure + 1
    assert not list((get_private_storage().root / f"lectures/{lecture.id}/audio").glob("*"))
    assert await _charges(real_sessions, committed_user) == (0, 30, [])


async def test_slow_storage_does_not_hold_the_user_lock(
    api: httpx.AsyncClient,
    real_sessions: Sessions,
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", 0)
    monkeypatch.setattr(narration, "SAVE_PREVIEW_TIMEOUT_SEC", 0.5)
    async with real_sessions() as db:
        lecture = await _lecture(db, committed_user, _deck("Một"))

    async def never_ends(*_args: Any, **_options: Any) -> str:
        await asyncio.sleep(60)
        return ""

    monkeypatch.setattr(LocalStorageProvider, "upload_bytes", never_ends)
    async with asyncio.timeout(20):
        response = await api.post(
            f"{LECTURES}/{lecture.id}/narration/preview", json={"slide_id": "s1"}
        )

    assert response.status_code == 503
    assert await _charges(real_sessions, committed_user) == (0, 30, [])


async def test_preview_releases_the_db_connection_while_waiting(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    lecture = await _lecture(db_session, normal_user, _deck("Một"))
    in_transaction: list[bool] = []
    download, synthesize = LocalStorageProvider.download_bytes, TTSService.synthesize

    async def watched_download(self: LocalStorageProvider, key: str) -> bytes:
        in_transaction.append(db_session.in_transaction())
        return await download(self, key)

    async def watched_synthesize(self: TTSService, **options: Any) -> tuple[bytes, str]:
        in_transaction.append(db_session.in_transaction())
        return await synthesize(self, **options)

    monkeypatch.setattr(LocalStorageProvider, "download_bytes", watched_download)
    monkeypatch.setattr(TTSService, "synthesize", watched_synthesize)

    response = await client.post(
        f"{LECTURES}/{lecture.id}/narration/preview",
        headers=user_headers,
        json={"slide_id": "s1"},
    )

    assert response.status_code == 200, response.text
    # Tra kho (wav, mp3) và đọc giọng khi không giữ kết nối; tra lại (wav, mp3) khi đang khóa user.
    assert in_transaction == [False, False, False, True, True]


@needs_ffmpeg
async def test_unreadable_voice_is_neither_saved_nor_charged(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", 0)
    lecture = await _lecture(db_session, normal_user, _deck("Một"))
    voices = [b"not audio", TTSService._build_mock_wav(duration_sec=2.0)]

    async def synthesize(self: TTSService, **_options: Any) -> Speech:
        return Speech(voices.pop(0), "wav")

    monkeypatch.setattr(TTSService, "synthesize", synthesize)

    async def listen() -> int:
        url = f"{LECTURES}/{lecture.id}/narration/preview"
        return (await client.post(url, headers=user_headers, json={"slide_id": "s1"})).status_code

    assert await listen() == 503
    assert not list((get_private_storage().root / f"lectures/{lecture.id}/audio").glob("*"))
    assert (normal_user.daily_preview_count, normal_user.credit_balance) == (0, 30)

    assert await listen() == 200
    assert (voices, normal_user.daily_preview_count, normal_user.credit_balance) == ([], 1, 29)


def _wav_without_sample_rate() -> bytes:
    wav = bytearray(TTSService._build_mock_wav(duration_sec=2.0))
    wav[24:28] = bytes(4)  # ô sample rate trong phần đầu file WAV
    return bytes(wav)


@needs_ffmpeg
@pytest.mark.parametrize(
    "broken", [b"not audio", _wav_without_sample_rate()], ids=["not-audio", "zero-sample-rate"]
)
async def test_unreadable_stored_voice_is_read_again(spoken: list[str], broken: bytes):
    """File hỏng lưu từ trước khi có bước kiểm tra."""
    slide = SlideDeckSpec.model_validate(_deck("Một")).slides[0]
    lecture_id, options = uuid4(), {"voice": "vi-male-1", "language": "vi", "speech_rate": 1.0}
    first = await voice_slide(lecture_id, slide, **options)
    await get_private_storage().upload_bytes(slide.audio_key, broken)

    again = await voice_slide(lecture_id, slide, **options)

    assert (again, spoken) == (first, ["Một", "Một"])
    assert await get_private_storage().download_bytes(slide.audio_key) == first.data


async def test_video_voice_is_read_again_when_storage_refuses(
    spoken: list[str], monkeypatch: pytest.MonkeyPatch
):
    """Dựng video không tính tiền theo file đã lưu, nên không để một đoạn làm hỏng cả video."""
    slide = SlideDeckSpec.model_validate(_deck("Một")).slides[0]
    lecture_id, options = uuid4(), {"voice": "vi-male-1", "language": "vi", "speech_rate": 1.0}
    await voice_slide(lecture_id, slide, **options)

    async def refuse(*_args: Any) -> bytes:
        raise _s3_error("SlowDown")

    monkeypatch.setattr(LocalStorageProvider, "download_bytes", refuse)

    await voice_slide(lecture_id, slide, **options)
    assert spoken == ["Một", "Một"]


# --- Video ---


async def test_video_needs_fresh_narration(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    deck = _deck("Một", "", "Ba")
    deck["slides"][2]["title"] = "Đã đổi"
    lecture = await _lecture(db_session, normal_user, deck)

    response = await client.post(f"{LECTURES}/{lecture.id}/videos", headers=user_headers, json={})

    assert response.status_code == 409
    detail = response.json()["detail"]
    assert (detail["code"], detail["slide_ids"]) == ("narration_not_ready", ["s2", "s3"])
    await db_session.refresh(normal_user)
    assert normal_user.credit_balance == 30


async def test_video_is_built_from_the_snapshot(
    sessions: Sessions, committed_user: User, spoken: list[str], rendered: list[SlideDeckSpec]
):
    async with sessions() as db:
        lecture = await _lecture(db, committed_user, _deck("Một", "Hai"))
    first = await _start(sessions, lecture, RunKind.VIDEO, {"video": VIDEO})
    # Giáo viên sửa lời slide 2 trong lúc video đang dựng.
    async with sessions() as db:
        edited = await db.get_one(Lecture, lecture.id)
        edited.deck_json = _deck("Một", "Hai mới")
        await db.commit()

    assert await video_worker.run_video({}, str(first.id)) == "completed"

    assert sorted(spoken) == ["Hai", "Một"]
    assert [signed_key(s.audio_url) for s in rendered[0].slides] == [
        s.audio_key for s in rendered[0].slides
    ]
    job = await _get(sessions, first)
    assert "/files/" not in json.dumps(job.deck_snapshot)
    assert await get_private_storage().download_bytes(job.video_key) == b"mp4 1"
    durations = [slide.estimated_duration_sec for slide in rendered[0].slides]
    assert job.video_chapters == [
        {"title": "Ý 1", "start_sec": 0.0},
        {"title": "Ý 2", "start_sec": durations[0]},
    ]
    saved = await _get(sessions, lecture)
    assert saved.deck_json["slides"][1]["narration_script"] == "Hai mới"
    assert saved.render_options["video"]["voice"] == "vi-male-1"

    # Dựng lại: chỉ slide đã đổi lời phải đọc lại, video cũ còn nguyên.
    second = await _start(sessions, lecture, RunKind.VIDEO, {"video": VIDEO})
    assert await video_worker.run_video({}, str(second.id)) == "completed"
    assert sorted(spoken) == ["Hai", "Hai mới", "Một"]
    assert await get_private_storage().download_bytes(job.video_key) == b"mp4 1"


async def test_video_subtitles_follow_the_voice(
    sessions: Sessions,
    committed_user: User,
    rendered: list[SlideDeckSpec],
    monkeypatch: pytest.MonkeyPatch,
):
    texts: list[str] = []

    async def synthesize(self: TTSService, *, text: str, **_options: Any) -> Speech:
        texts.append(text)
        # Slide "Hai" giống âm thanh từ worker bản cũ: không có mốc.
        captions = [Caption(text=text, start=0.0, end=1.8)] if text == "Một" else None
        # Hai đoạn dài khác nhau để mã âm thanh cũng khác nhau.
        wav = TTSService._build_mock_wav(duration_sec=2.0 if captions else 3.0)
        return Speech(wav, "wav", captions)

    monkeypatch.setattr(TTSService, "synthesize", synthesize)
    async with sessions() as db:
        lecture = await _lecture(db, committed_user, _deck("Một", "Hai"))

    # Lần hai lấy lại âm thanh đã lưu mà vẫn có phụ đề khớp giọng.
    for _ in range(2):
        job = await _start(sessions, lecture, RunKind.VIDEO, {"video": VIDEO})
        assert await video_worker.run_video({}, str(job.id)) == "completed"
        snapshot = (await _get(sessions, job)).deck_snapshot
        assert all("captions" not in slide for slide in snapshot["slides"])

    assert sorted(texts) == ["Hai", "Một"]
    assert [[slide.captions for slide in deck.slides] for deck in rendered] == [
        [[Caption(text="Một", start=0.0, end=1.8)], None]
    ] * 2


async def test_failed_video_is_refunded(
    sessions: Sessions, committed_user: User, monkeypatch: pytest.MonkeyPatch
):
    async def broken(self: TTSService, **_options: Any) -> tuple[bytes, str]:
        raise RuntimeError("TTS is down")

    monkeypatch.setattr(TTSService, "synthesize", broken)
    async with sessions() as db:
        lecture = await _lecture(db, committed_user, _deck("Một", "Hai"))
    job = await _start(sessions, lecture, RunKind.VIDEO, {"video": VIDEO})

    with pytest.raises(RuntimeError, match="TTS is down"):
        await video_worker.run_video({}, str(job.id))

    assert (await _get(sessions, job)).status == LectureJobStatus.FAILED
    async with sessions() as db:
        amounts = await db.scalars(
            select(CreditTransaction.amount)
            .where(CreditTransaction.user_id == committed_user.id)
            .order_by(CreditTransaction.created_at)
        )
        assert amounts.all() == [-15, 15]


async def test_download_video(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user, _deck("Một"))
    empty = await _lecture(db_session, normal_user, _deck("Một"))
    key = await get_private_storage().upload_bytes(f"lectures/{lecture.id}/videos/a.mp4", b"mp4")
    job = LectureJob(
        lecture_id=lecture.id,
        user_id=normal_user.id,
        kind=RunKind.VIDEO,
        status=LectureJobStatus.COMPLETED,
        video_key=key,
    )
    db_session.add(job)
    await db_session.commit()
    db_session.expunge_all()  # để API tự nạp lại bài kèm jobs, như một request thật

    missing = await client.get(f"{LECTURES}/{empty.id}/video.mp4", headers=user_headers)
    assert missing.status_code == 404
    redirect = await client.get(f"{LECTURES}/{lecture.id}/video.mp4", headers=user_headers)
    assert redirect.status_code == 307
    response = await client.get(redirect.headers["location"])  # URL có hạn, không cần đăng nhập
    assert (response.status_code, response.content) == (200, b"mp4")
    assert response.headers["content-type"] == "video/mp4"
