"""Thu hồi lần chạy bị treo khi worker chết đột ngột (PR-CORE-05)."""

import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import runs
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.workers import common, reaper
from app.workers.settings import WorkerSettings

DECK = {"deck_title": "Quang hợp", "slides": [{"slide_number": 1, "title": "Mở đầu"}]}


class FakeRedis:
    def __init__(self) -> None:
        self.queued: set[str] = set()
        self.in_progress: set[str] = set()

    async def zscore(self, queue: str, job_id: str) -> float | None:
        assert queue == "arq:queue"
        return 1.0 if job_id in self.queued else None

    async def exists(self, key: str) -> int:
        return int(key.removeprefix("arq:in-progress:") in self.in_progress)

    def add(self, job: LectureJob, *, in_progress: bool) -> None:
        """ARQ giữ job trong hàng đợi cho tới khi xong, kể cả lúc đang chạy."""
        self.queued.add(f"run:{job.id}")
        if in_progress:
            self.in_progress.add(f"run:{job.id}")


@pytest.fixture
def events(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    sent: list[tuple[str, str]] = []

    async def publish(lecture_id: str, event: str, data: dict) -> None:
        sent.append((data["job_id"], event))

    monkeypatch.setattr(runs, "publish_lecture_event", publish)
    return sent


@pytest.fixture
def session(
    db_session: AsyncSession, events: list, monkeypatch: pytest.MonkeyPatch
) -> AsyncSession:
    """Cho reaper dùng db_session: nó quét cả bảng, nên phải rollback để không đụng dữ liệu thật."""

    @asynccontextmanager
    async def shared_session():
        yield db_session

    monkeypatch.setattr(reaper, "AsyncSessionLocal", shared_session)
    return db_session


async def _add_run(session: AsyncSession, *, idle_minutes: int, **fields) -> LectureJob:
    """Một lần chạy của người dùng còn 0 credit, im lặng đã `idle_minutes` phút."""
    user = User(
        email=f"{uuid.uuid4()}@example.com", hashed_password="not-a-real-hash", credit_balance=0
    )
    lecture = Lecture(
        user=user, title="Quang hợp", status=LectureStatus.SLIDES_READY, deck_json=DECK
    )
    fields = {"kind": RunKind.SLIDES, "credit_cost": 10} | fields
    job = LectureJob(
        user=user,
        lecture=lecture,
        status=fields.pop("status", LectureJobStatus.GENERATING_DECK),
        updated_at=datetime.now(UTC) - timedelta(minutes=idle_minutes),
        **fields,
    )
    session.add(job)
    await session.commit()
    return job


async def _state(session: AsyncSession, job: LectureJob) -> tuple[LectureJobStatus, int]:
    row = await session.execute(
        select(LectureJob.status, User.credit_balance)
        .join(User, LectureJob.user_id == User.id)
        .where(LectureJob.id == job.id)
    )
    return tuple(row.one())


async def test_reaps_stale_runs_and_refunds_each_cost(session: AsyncSession, events: list):
    slides = await _add_run(session, idle_minutes=30)
    video = await _add_run(
        session,
        idle_minutes=30,
        kind=RunKind.VIDEO,
        credit_cost=15,
        status=LectureJobStatus.ASSEMBLING_VIDEO,
    )
    recent = await _add_run(session, idle_minutes=3)

    redis = FakeRedis()
    # Worker bị SIGKILL thì khóa in-progress vẫn còn; job kia đã mất hẳn khỏi Redis.
    redis.add(slides, in_progress=True)
    redis.add(recent, in_progress=True)
    await reaper.reap_stale_jobs({"redis": redis})
    await reaper.reap_stale_jobs({"redis": redis})

    assert await _state(session, slides) == (LectureJobStatus.FAILED, 10)
    assert await _state(session, video) == (LectureJobStatus.FAILED, 15)
    assert await _state(session, recent) == (LectureJobStatus.GENERATING_DECK, 0)
    assert events.count((str(slides.id), "failed")) == 1
    assert events.count((str(video.id), "failed")) == 1
    refunds = await session.scalars(
        select(CreditTransaction.amount).where(CreditTransaction.lecture_job_id == video.id)
    )
    assert refunds.all() == [15]
    lecture = await session.get_one(Lecture, video.lecture_id, populate_existing=True)
    assert (lecture.status, lecture.deck_json) == (LectureStatus.SLIDES_READY, DECK)


async def test_run_waiting_in_queue_is_kept(session: AsyncSession):
    waiting = await _add_run(session, idle_minutes=90, status=LectureJobStatus.QUEUED)
    redis = FakeRedis()
    redis.add(waiting, in_progress=False)

    await reaper.reap_stale_jobs({"redis": redis})

    assert await _state(session, waiting) == (LectureJobStatus.QUEUED, 0)


async def test_dead_run_is_reaped_once_after_its_lock_expired(session: AsyncSession, events: list):
    """Worker chết giữa chừng, khóa in-progress đã hết hạn nên job trông như đang chờ."""
    dead = await _add_run(session, idle_minutes=26)
    redis = FakeRedis()
    redis.add(dead, in_progress=False)

    assert await reaper.reap_stale_jobs({"redis": redis}) == 1
    assert await reaper.reap_stale_jobs({"redis": redis}) == 0

    assert await _state(session, dead) == (LectureJobStatus.FAILED, 10)
    assert events == [(str(dead.id), "failed")]


async def test_finished_runs_are_ignored(session: AsyncSession):
    jobs = [await _add_run(session, idle_minutes=90, status=s) for s in runs.FINISHED_STATUSES]

    await reaper.reap_stale_jobs({"redis": FakeRedis()})

    for job in jobs:
        assert await _state(session, job) == (job.status, 0)


async def test_run_that_just_came_alive_is_kept(session: AsyncSession):
    job = await _add_run(session, idle_minutes=0)

    assert not await runs.refund_failed_run(
        session,
        job_id=job.id,
        reason="Lỗi",
        stale_before=datetime.now(UTC) - reaper.STALE_AFTER,
    )
    await session.refresh(job)
    assert await _state(session, job) == (LectureJobStatus.GENERATING_DECK, 0)


async def test_one_broken_run_does_not_block_the_others(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    jobs = [await _add_run(session, idle_minutes=30) for _ in range(2)]
    refund = reaper.refund_failed_run
    calls = 0

    async def fail_first(*args, **kwargs) -> bool:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("Database hiccup")
        return await refund(*args, **kwargs)

    monkeypatch.setattr(reaper, "refund_failed_run", fail_first)
    await reaper.reap_stale_jobs({"redis": FakeRedis()})

    statuses = {(await _state(session, job))[0] for job in jobs}
    assert statuses == {LectureJobStatus.FAILED, LectureJobStatus.GENERATING_DECK}


async def test_running_job_keeps_itself_fresh(
    real_sessions: async_sessionmaker[AsyncSession],
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(common, "AsyncSessionLocal", real_sessions)
    monkeypatch.setattr(common, "HEARTBEAT_SEC", 0.05)
    long_ago = datetime.now(UTC) - timedelta(hours=1)
    job = LectureJob(
        user_id=committed_user.id,
        lecture=Lecture(user_id=committed_user.id, title="Quang hợp"),
        kind=RunKind.VIDEO,
        updated_at=long_ago,
    )
    async with real_sessions() as session:
        session.add(job)
        await session.commit()

    async def updated_at() -> datetime:
        async with real_sessions() as session:
            return (await session.get_one(LectureJob, job.id)).updated_at

    @common.lecture_run
    async def silent_run(ctx: dict, job_id: str) -> str:
        """Một chặng dài không gọi update_progress."""
        at_start = await updated_at()
        assert at_start > long_ago
        async with asyncio.timeout(5):
            while await updated_at() == at_start:
                await asyncio.sleep(0.02)
        return "done"

    assert await silent_run({}, str(job.id)) == "done"

    after_run = await updated_at()
    await asyncio.sleep(0.15)
    assert await updated_at() == after_run


async def test_progress_without_change_still_refreshes(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    async def ignore_event(*args) -> None: ...

    monkeypatch.setattr(common, "publish_lecture_event", ignore_event)
    job = await _add_run(session, idle_minutes=30)

    await common.update_progress(session, job, job.status, job.progress, "Vẫn đang soạn")

    updated_at = await session.scalar(select(LectureJob.updated_at).where(LectureJob.id == job.id))
    assert datetime.now(UTC) - updated_at < timedelta(minutes=1)


def test_reaper_runs_every_five_minutes_before_arq_retries():
    [job] = WorkerSettings.cron_jobs
    assert job.coroutine is reaper.reap_stale_jobs
    assert job.minute == set(range(0, 60, 5))
    # ARQ chạy lại job của worker đã chết khi khóa in-progress hết hạn, sau job_timeout.
    next_sweep = timedelta(minutes=5)
    assert reaper.STALE_AFTER + next_sweep < timedelta(seconds=WorkerSettings.job_timeout)
