"""Lỗi tạm thời: tự chạy lại đúng một lần rồi mới đặt failed và hoàn tiền."""

import asyncio
import uuid
from collections import Counter
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
import pytest
from botocore.exceptions import ConnectTimeoutError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.storage import LocalStorageProvider
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import runs
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.deletion import delete_lecture
from app.domains.lectures.models import LectureJob, LectureJobStatus, RunKind
from app.media import ImageGenService, RemotionClient, TTSService
from app.workers import common
from app.workers.runs import image as image_worker
from app.workers.runs import narration as narration_worker
from app.workers.runs import outline as outline_worker
from app.workers.runs import slides as slides_worker
from app.workers.runs import video as video_worker
from tests.sample_files import make_image
from tests.test_outline_flow import _committed_lecture
from tests.test_slides_run import OUTLINE
from tests.test_worker_checkpoints import FakePool, _deck, _lecture_with, _reload, _start

Sessions = async_sessionmaker[AsyncSession]
Run = Callable[[dict[str, Any], str], Awaitable[str]]
BUSY = httpx.ConnectError("service is down")


@pytest.fixture
def events() -> list[tuple[str, dict]]:
    return []


@pytest.fixture(autouse=True)
def sessions(
    monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions, events: list[tuple[str, dict]]
) -> Sessions:
    """Worker dùng DB thật, chạy lại ngay không chờ; hàng đợi và sự kiện là giả."""

    async def get_pool() -> FakePool:
        return FakePool()

    async def publish(_lecture_id: str, event: str, data: dict) -> None:
        events.append((event, data))

    monkeypatch.setattr(common, "RETRY_DELAY_SEC", 0)
    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    monkeypatch.setattr(runs, "publish_lecture_event", publish)
    monkeypatch.setattr(common, "publish_lecture_event", publish)
    workers = (image_worker, narration_worker, outline_worker, slides_worker, video_worker)
    for module in (common, *workers):
        monkeypatch.setattr(module, "AsyncSessionLocal", real_sessions)
    return real_sessions


class FakeRun:
    """Một lần chạy: mỗi lượt lấy một bước, là lỗi để ném, sự kiện để chờ, hoặc kết quả."""

    def __init__(self, *steps: Exception | asyncio.Event | str) -> None:
        self.steps = list(steps)
        self.tries = 0
        self.wrapped = common.lecture_run(self._run)

    async def _run(self, _ctx: dict[str, Any], job_id: str) -> str:
        step = self.steps[self.tries]
        self.tries += 1
        await self._leave_queue(job_id)
        if isinstance(step, asyncio.Event):
            step.set()
            await asyncio.Event().wait()
        if isinstance(step, Exception):
            raise step
        return step

    async def _leave_queue(self, job_id: str) -> None:
        async with common.AsyncSessionLocal() as db:
            job = await db.get_one(LectureJob, uuid.UUID(job_id))
            await common.update_progress(db, job, LectureJobStatus.GENERATING_DECK, 40, "...")

    async def __call__(self, job_id: uuid.UUID) -> str:
        return await self.wrapped({}, str(job_id))


async def _slides_job(sessions: Sessions, user: User) -> uuid.UUID:
    """Lần chạy giá 10 credit; người dùng của test có 30."""
    lecture = await _committed_lecture(sessions, user, outline_json=OUTLINE)
    return await _start(sessions, lecture, RunKind.SLIDES)


async def _outcome(sessions: Sessions, job_id: uuid.UUID) -> tuple[LectureJobStatus, list[int]]:
    _, job, amounts = await _reload(sessions, job_id)
    return job.status, sorted(amounts)


async def _wait_for_retry(sessions: Sessions, job_id: uuid.UUID) -> None:
    """Chờ tới lúc lần chạy đang đợi để chạy lại."""
    async with asyncio.timeout(10):
        while True:
            _, job, _ = await _reload(sessions, job_id)
            if (job.run_input or {}).get("retried"):
                assert job.status == LectureJobStatus.QUEUED
                return
            await asyncio.sleep(0.02)


async def _cancel(sessions: Sessions, job_id: uuid.UUID) -> None:
    _, job, _ = await _reload(sessions, job_id)
    async with sessions() as db:
        await runs.cancel_run(db, lecture_id=job.lecture_id, job_id=job_id)


async def _shut_down(task: asyncio.Task) -> None:
    """Hủy như ARQ làm khi worker nhận SIGTERM."""
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


# --- Quy tắc chung của lecture_run ---


async def test_temporary_error_is_retried_without_a_second_charge(
    sessions: Sessions, committed_user: User, events: list[tuple[str, dict]]
):
    job_id = await _slides_job(sessions, committed_user)
    run = FakeRun(BUSY, "completed")

    assert await run(job_id) == "completed"

    assert run.tries == 2
    assert (await _reload(sessions, job_id))[2] == [-10]
    assert [(name, data["status"], data["progress"]) for name, data in events] == [
        ("progress", "generating_deck", 40),
        ("progress", "queued", 40),
        ("progress", "generating_deck", 40),
    ]


async def test_second_temporary_error_fails_and_refunds_once(
    sessions: Sessions, committed_user: User, events: list[tuple[str, dict]]
):
    job_id = await _slides_job(sessions, committed_user)
    run = FakeRun(BUSY, BUSY, "completed")

    with pytest.raises(httpx.ConnectError):
        await run(job_id)

    assert run.tries == 2
    assert await _outcome(sessions, job_id) == (LectureJobStatus.FAILED, [-10, 10])
    assert [name for name, _ in events].count("failed") == 1
    assert await run(job_id) == "skipped"


async def test_other_errors_are_refunded_at_once(sessions: Sessions, committed_user: User):
    job_id = await _slides_job(sessions, committed_user)
    run = FakeRun(ValueError("bad JSON"), "completed")

    with pytest.raises(ValueError):
        await run(job_id)

    assert run.tries == 1
    assert await _outcome(sessions, job_id) == (LectureJobStatus.FAILED, [-10, 10])


async def test_worker_shutdown_while_waiting_does_not_give_another_retry(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    job_id = await _slides_job(sessions, committed_user)
    run = FakeRun(BUSY, BUSY, "completed")
    monkeypatch.setattr(common, "RETRY_DELAY_SEC", 60)
    task = asyncio.create_task(run(job_id))
    await _wait_for_retry(sessions, job_id)
    await _shut_down(task)
    assert await _outcome(sessions, job_id) == (LectureJobStatus.QUEUED, [-10])

    with pytest.raises(httpx.ConnectError):
        await run(job_id)  # ARQ chạy lại

    assert run.tries == 2
    assert await _outcome(sessions, job_id) == (LectureJobStatus.FAILED, [-10, 10])


async def test_worker_shutdown_during_the_retry_does_not_give_another_retry(
    sessions: Sessions, committed_user: User
):
    job_id = await _slides_job(sessions, committed_user)
    rerunning = asyncio.Event()
    run = FakeRun(BUSY, rerunning, BUSY, "completed")
    task = asyncio.create_task(run(job_id))
    async with asyncio.timeout(10):
        await rerunning.wait()
    await _shut_down(task)

    with pytest.raises(httpx.ConnectError):
        await run(job_id)

    assert run.tries == 3
    assert await _outcome(sessions, job_id) == (LectureJobStatus.FAILED, [-10, 10])


async def test_shutdown_before_any_error_still_leaves_one_retry(
    sessions: Sessions, committed_user: User
):
    job_id = await _slides_job(sessions, committed_user)
    started = asyncio.Event()
    run = FakeRun(started, BUSY, "completed")
    task = asyncio.create_task(run(job_id))
    async with asyncio.timeout(10):
        await started.wait()
    await _shut_down(task)

    assert await run(job_id) == "completed"
    assert run.tries == 3
    assert (await _reload(sessions, job_id))[2] == [-10]


async def test_stop_while_waiting_refunds_and_frees_the_lecture(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    job_id = await _slides_job(sessions, committed_user)
    run = FakeRun(BUSY, "completed")
    monkeypatch.setattr(common, "RETRY_DELAY_SEC", 0.5)
    task = asyncio.create_task(run(job_id))
    await _wait_for_retry(sessions, job_id)

    await _cancel(sessions, job_id)

    assert not task.done()
    assert await _outcome(sessions, job_id) == (LectureJobStatus.CANCELLED, [-10, 10])
    lecture, _, _ = await _reload(sessions, job_id)
    await _start(sessions, lecture, RunKind.SLIDES)  # bài không còn bị khóa
    assert await task == "stopped"
    assert run.tries == 1
    assert await _outcome(sessions, job_id) == (LectureJobStatus.CANCELLED, [-10, 10])


async def test_lecture_deleted_while_waiting_is_refunded_once(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    """Bấm Dừng lúc chờ chạy lại rồi xóa bài: worker dậy không thấy lần chạy thì thôi."""
    job_id = await _slides_job(sessions, committed_user)
    lecture, _, _ = await _reload(sessions, job_id)
    run = FakeRun(BUSY, "completed")
    monkeypatch.setattr(common, "RETRY_DELAY_SEC", 0.5)
    task = asyncio.create_task(run(job_id))
    await _wait_for_retry(sessions, job_id)

    await _cancel(sessions, job_id)
    async with sessions() as db:
        await delete_lecture(db, lecture_id=lecture.id, user_id=committed_user.id)

    assert not task.done()
    assert await task == "stopped"
    assert run.tries == 1
    async with sessions() as db:
        amounts = await db.scalars(
            select(CreditTransaction.amount).where(CreditTransaction.user_id == committed_user.id)
        )
        assert sorted(amounts) == [-10, 10]


async def test_stop_during_the_retry_is_not_refunded(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    monkeypatch.setattr(common, "HEARTBEAT_SEC", 0.05)
    job_id = await _slides_job(sessions, committed_user)
    rerunning = asyncio.Event()
    task = asyncio.create_task(FakeRun(BUSY, rerunning)(job_id))
    async with asyncio.timeout(10):
        await rerunning.wait()
        await _cancel(sessions, job_id)
        assert await task == "stopped"
    assert await _outcome(sessions, job_id) == (LectureJobStatus.CANCELLED, [-10])


async def test_temporary_error_after_stop_changes_nothing(sessions: Sessions, committed_user: User):
    job_id = await _slides_job(sessions, committed_user)
    tries = 0

    @common.lecture_run
    async def stopped_then_broken(_ctx: dict, _job_id: str) -> str:
        nonlocal tries
        tries += 1
        async with sessions() as db:
            job = await db.get_one(LectureJob, job_id)
            await common.update_progress(db, job, LectureJobStatus.GENERATING_DECK, 40, "...")
        await _cancel(sessions, job_id)
        raise BUSY

    assert await stopped_then_broken({}, str(job_id)) == "stopped"
    assert tries == 1
    assert await _outcome(sessions, job_id) == (LectureJobStatus.CANCELLED, [-10])


async def test_run_reaped_while_waiting_is_refunded_once(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    job_id = await _slides_job(sessions, committed_user)
    run = FakeRun(BUSY, "completed")
    monkeypatch.setattr(common, "RETRY_DELAY_SEC", 0.5)
    task = asyncio.create_task(run(job_id))
    await _wait_for_retry(sessions, job_id)
    async with sessions() as db:
        assert await runs.refund_failed_run(db, job_id=job_id, reason="Treo")

    assert await task == "stopped"
    assert run.tries == 1
    assert await _outcome(sessions, job_id) == (LectureJobStatus.FAILED, [-10, 10])


async def test_stop_before_the_retry_does_anything_is_refunded(
    sessions: Sessions, committed_user: User
):
    job_id = await _slides_job(sessions, committed_user)
    tries = 0

    @common.lecture_run
    async def stopped_at_retry(_ctx: dict, _job_id: str) -> str:
        nonlocal tries
        tries += 1
        if tries == 1:
            raise BUSY
        await _cancel(sessions, job_id)
        async with sessions() as db:
            job = await db.get_one(LectureJob, job_id)
            await common.update_progress(db, job, LectureJobStatus.GENERATING_DECK, 40, "...")
        raise AssertionError("Lần chạy phải dừng trước khi gọi AI")

    assert await stopped_at_retry({}, str(job_id)) == "stopped"
    assert tries == 2
    assert await _outcome(sessions, job_id) == (LectureJobStatus.CANCELLED, [-10, 10])


async def test_late_error_is_not_retried(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    monkeypatch.setattr(common, "RETRY_BEFORE_SEC", 0)
    job_id = await _slides_job(sessions, committed_user)
    run = FakeRun(BUSY, "completed")

    with pytest.raises(httpx.ConnectError):
        await run(job_id)

    assert run.tries == 1
    assert await _outcome(sessions, job_id) == (LectureJobStatus.FAILED, [-10, 10])


@pytest.mark.parametrize("delay", [0, 60], ids=["rerunning", "waiting"])
async def test_both_tries_share_one_deadline(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User, delay: float
):
    monkeypatch.setattr(common, "RUN_TIMEOUT_SEC", 1)
    monkeypatch.setattr(common, "RETRY_DELAY_SEC", delay)
    job_id = await _slides_job(sessions, committed_user)

    async with asyncio.timeout(10):
        with pytest.raises(TimeoutError):
            await FakeRun(BUSY, asyncio.Event())(job_id)

    _, job, amounts = await _reload(sessions, job_id)
    assert (job.status, job.error_message) == (LectureJobStatus.FAILED, "Quá thời gian xử lý.")
    assert sorted(amounts) == [-10, 10]


async def test_waiting_run_keeps_its_heartbeat(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    """Reaper chỉ thu hồi lần chạy im lặng, nên lúc chờ vẫn phải báo còn sống."""
    monkeypatch.setattr(common, "HEARTBEAT_SEC", 0.05)
    monkeypatch.setattr(common, "RETRY_DELAY_SEC", 1)
    job_id = await _slides_job(sessions, committed_user)
    task = asyncio.create_task(FakeRun(BUSY, "completed")(job_id))
    await _wait_for_retry(sessions, job_id)
    _, before, _ = await _reload(sessions, job_id)
    await asyncio.sleep(0.4)
    _, after, _ = await _reload(sessions, job_id)
    assert after.status == LectureJobStatus.QUEUED
    assert after.updated_at > before.updated_at
    assert await task == "completed"


# --- Từng loại lần chạy ---


async def test_outline_retry_tells_the_web_to_start_over(
    monkeypatch: pytest.MonkeyPatch,
    sessions: Sessions,
    committed_user: User,
    events: list[tuple[str, dict]],
):
    lecture = await _committed_lecture(sessions, committed_user)
    job_id = await _start(sessions, lecture, RunKind.OUTLINE)
    plan = LectureComposer._plan_curriculum
    calls = 0

    async def cut_off_once(self: LectureComposer, **options: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 1:
            await options["on_event"]("plan_chunk", {"delta": "nửa chừng"})
            raise BUSY
        return await plan(self, **options)

    monkeypatch.setattr(LectureComposer, "_plan_curriculum", cut_off_once)

    assert await outline_worker.run_outline({}, str(job_id)) == "completed"

    # Web xóa chữ khi thấy queued hoặc analyzing; mọi chữ sau đó là của lượt mới.
    steps = [
        data["status"] if name == "progress" else name
        for name, data in events
        if name in ("progress", "plan_chunk")
    ]
    first_chunk = steps.index("plan_chunk")
    assert steps[first_chunk : first_chunk + 4] == ["plan_chunk", "queued", "analyzing", "planning"]
    assert "plan_chunk" in steps[first_chunk + 4 :]
    assert (await _reload(sessions, job_id))[0].outline_json


async def test_slides_retry_continues_from_the_draft(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    job_id = await _slides_job(sessions, committed_user)
    write_slides, finish_run = LectureComposer.write_slides, common.finish_run
    calls: Counter[str] = Counter()

    async def count_writes(self: LectureComposer, **options: Any) -> Any:
        calls["write"] += 1
        return await write_slides(self, **options)

    async def fail_once(*args: Any) -> bool:
        calls["finish"] += 1
        if calls["finish"] == 1:
            raise BUSY
        return await finish_run(*args)

    monkeypatch.setattr(LectureComposer, "write_slides", count_writes)
    monkeypatch.setattr(slides_worker, "finish_run", fail_once)

    assert await slides_worker.run_slides({}, str(job_id)) == "completed"

    assert calls == Counter(write=1, finish=2)
    lecture, _, amounts = await _reload(sessions, job_id)
    assert lecture.deck_json["slides"]
    assert amounts == [-10]


@pytest.mark.parametrize("recovers", [True, False])
async def test_image_retry_draws_only_missing_images(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User, recovers: bool
):
    lecture = await _lecture_with(sessions, committed_user, _deck(3))
    prompts = {"s1": "một", "s2": "hai", "s3": "ba"}
    job_id = await _start(sessions, lecture, RunKind.IMAGE, run_input={"prompts": prompts})
    drawn: Counter[str] = Counter()

    async def generate(self: ImageGenService, *, prompt: str, **_options: Any) -> bytes:
        prompt = prompt.split(",")[0]  # phần sau là phong cách của gói môn
        drawn[prompt] += 1
        if prompt == "ba" and (drawn[prompt] == 1 or not recovers):
            raise BUSY
        return make_image()

    monkeypatch.setattr(ImageGenService, "generate_image", generate)

    assert await image_worker.run_image({}, str(job_id)) == "completed"

    assert drawn == Counter({"một": 1, "hai": 1, "ba": 2})
    saved, _, amounts = await _reload(sessions, job_id)
    sources = [slide["image_source"] for slide in saved.deck_json["slides"]]
    assert sources == ["ai", "ai", "ai" if recovers else None]
    assert sorted(amounts) == ([-6] if recovers else [-6, 2])


async def test_late_image_error_keeps_the_drawn_images(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    """Không còn giờ để chạy lại: giữ hình đã vẽ, hoàn tiền hình lỗi."""
    monkeypatch.setattr(common, "RETRY_BEFORE_SEC", 0)
    lecture = await _lecture_with(sessions, committed_user, _deck(2))
    prompts = {"s1": "một", "s2": "hai"}
    job_id = await _start(sessions, lecture, RunKind.IMAGE, run_input={"prompts": prompts})

    async def generate(self: ImageGenService, *, prompt: str, **_options: Any) -> bytes:
        prompt = prompt.split(",")[0]  # phần sau là phong cách của gói môn
        if prompt == "hai":
            raise BUSY
        return make_image()

    monkeypatch.setattr(ImageGenService, "generate_image", generate)

    assert await image_worker.run_image({}, str(job_id)) == "completed"

    saved, _, amounts = await _reload(sessions, job_id)
    assert [slide["image_source"] for slide in saved.deck_json["slides"]] == ["ai", None]
    assert sorted(amounts) == [-4, 2]


@pytest.mark.parametrize(
    ("failing", "calls", "written"),
    [({"s1", "s2"}, 4, 2), ({"s1"}, 2, 1)],
    ids=["all-failed", "one-failed"],
)
async def test_narration_retries_only_when_nothing_was_written(
    monkeypatch: pytest.MonkeyPatch,
    sessions: Sessions,
    committed_user: User,
    failing: set[str],
    calls: int,
    written: int,
):
    lecture = await _lecture_with(sessions, committed_user, _deck(2))
    job_id = await _start(sessions, lecture, RunKind.NARRATION)
    tried: Counter[str] = Counter()

    async def write(self: LectureComposer, *, slide: Any, **_options: Any) -> str:
        tried[slide.slide_id] += 1
        if slide.slide_id in failing and tried[slide.slide_id] == 1:
            raise BUSY
        return "Lời đọc"

    monkeypatch.setattr(LectureComposer, "write_narration", write)

    assert await narration_worker.run_narration({}, str(job_id)) == "completed"

    assert tried.total() == calls
    saved, _, _ = await _reload(sessions, job_id)
    scripts = [slide["narration_script"] for slide in saved.deck_json["slides"]]
    assert scripts.count("Lời đọc") == written


@pytest.fixture
async def video_with_broken_upload(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
) -> tuple[uuid.UUID, list[str]]:
    """Lần chạy video mà lần lưu MP4 đầu tiên lỗi. Trả mã lần chạy và các lời đã gọi TTS."""
    deck = _deck(2)
    for slide in deck.slides:
        slide.narration_script = f"Lời {slide.slide_id}"
    lecture = await _lecture_with(sessions, committed_user, deck)
    job_id = await _start(
        sessions, lecture, RunKind.VIDEO, run_input={"video": {"voice": "vi-male-1"}}
    )
    synthesize, upload = TTSService.synthesize, LocalStorageProvider.upload_bytes
    voiced: list[str] = []
    videos = 0

    async def counted(self: TTSService, *, text: str, **options: Any) -> tuple[bytes, str]:
        voiced.append(text)
        return await synthesize(self, text=text, **options)

    async def render(self: RemotionClient, *_args: Any, **_options: Any) -> bytes:
        return b"mp4"

    async def fail_once(self: LocalStorageProvider, key: str, data: bytes, **options: Any) -> str:
        nonlocal videos
        if data == b"mp4":
            videos += 1
            if videos == 1:
                raise ConnectTimeoutError(endpoint_url="http://s3")
        return await upload(self, key, data, **options)

    monkeypatch.setattr(TTSService, "synthesize", counted)
    monkeypatch.setattr(RemotionClient, "render_video", render)
    monkeypatch.setattr(LocalStorageProvider, "upload_bytes", fail_once)
    return job_id, voiced


async def test_video_retry_does_not_voice_again(
    sessions: Sessions, video_with_broken_upload: tuple[uuid.UUID, list[str]]
):
    job_id, voiced = video_with_broken_upload

    assert await video_worker.run_video({}, str(job_id)) == "completed"

    assert sorted(voiced) == ["Lời s1", "Lời s2"]
    _, job, amounts = await _reload(sessions, job_id)
    assert (bool(job.video_key), amounts) == (True, [-15])


async def test_stop_while_waiting_refunds_a_video_that_was_already_voiced(
    monkeypatch: pytest.MonkeyPatch,
    sessions: Sessions,
    video_with_broken_upload: tuple[uuid.UUID, list[str]],
):
    job_id, voiced = video_with_broken_upload
    monkeypatch.setattr(common, "RETRY_DELAY_SEC", 0.5)
    task = asyncio.create_task(video_worker.run_video({}, str(job_id)))
    await _wait_for_retry(sessions, job_id)

    await _cancel(sessions, job_id)

    assert await task == "stopped"
    assert len(voiced) == 2
    assert await _outcome(sessions, job_id) == (LectureJobStatus.CANCELLED, [-15, 15])
