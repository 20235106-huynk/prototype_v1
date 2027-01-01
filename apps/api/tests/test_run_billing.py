"""Tính phí, hoàn tiền và hạn mức miễn phí của từng lần chạy (PR-FLOW-02)."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.domains.auth.deps import get_current_user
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
from app.domains.lectures.pricing import cost_within_quota, free_runs_left
from app.main import app
from app.workers import common
from app.workers.settings import WorkerSettings

Sessions = async_sessionmaker[AsyncSession]
OUTLINE = [{"title": "Mở đầu"}]


class FakeQueue:
    """Thay cho Redis: ghi lại job được đưa vào hàng đợi và sự kiện gửi cho web."""

    def __init__(self) -> None:
        self.jobs: list[tuple[str, str]] = []
        self.events: list[tuple[str, dict]] = []
        self.broken = False

    async def enqueue_job(self, name: str, job_id: str, *, _job_id: str) -> None:
        if self.broken:
            raise ConnectionError("Redis is down")
        assert _job_id == f"run:{job_id}"
        self.jobs.append((name, job_id))

    async def publish(self, lecture_id: str, event: str, data: dict) -> None:
        if self.broken:
            raise ConnectionError("Redis is down")
        self.events.append((event, data))


@pytest.fixture
def queue(monkeypatch: pytest.MonkeyPatch) -> FakeQueue:
    fake = FakeQueue()

    async def get_pool() -> FakeQueue:
        return fake

    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    monkeypatch.setattr(runs, "publish_lecture_event", fake.publish)
    return fake


@pytest.fixture
def worker_sessions(monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions) -> Sessions:
    monkeypatch.setattr(common, "AsyncSessionLocal", real_sessions)
    return real_sessions


async def _add_lecture(sessions: Sessions, user: User, **fields) -> Lecture:
    fields = {"status": LectureStatus.OUTLINE_READY, "outline_json": OUTLINE} | fields
    lecture = Lecture(user_id=user.id, title="Quang hợp", **fields)
    async with sessions() as session:
        session.add(lecture)
        await session.commit()
    return lecture


async def _start(sessions: Sessions, lecture: Lecture, **options) -> LectureJob:
    async with sessions() as session:
        return await runs.start_run(
            session, lecture_id=lecture.id, **{"kind": RunKind.SLIDES} | options
        )


async def _balance(sessions: Sessions, user: User) -> int | None:
    async with sessions() as session:
        return await session.scalar(select(User.credit_balance).where(User.id == user.id))


async def _amounts(sessions: Sessions, user: User) -> list[int]:
    async with sessions() as session:
        query = (
            select(CreditTransaction.amount)
            .where(CreditTransaction.user_id == user.id)
            .order_by(CreditTransaction.created_at)
        )
        return list((await session.scalars(query)).all())


async def _run_count(sessions: Sessions, user: User) -> int | None:
    async with sessions() as session:
        return await session.scalar(
            select(func.count()).select_from(LectureJob).where(LectureJob.user_id == user.id)
        )


async def _get_run(sessions: Sessions, job_id: uuid.UUID) -> LectureJob:
    async with sessions() as session:
        return await session.get_one(LectureJob, job_id)


async def test_double_click_charges_once(
    real_sessions: Sessions, committed_user: User, queue: FakeQueue
):
    lecture = await _add_lecture(real_sessions, committed_user)

    results = await asyncio.gather(
        _start(real_sessions, lecture), _start(real_sessions, lecture), return_exceptions=True
    )

    [job] = [r for r in results if isinstance(r, LectureJob)]
    [error] = [r for r in results if isinstance(r, HTTPException)]
    assert error.status_code == 409
    assert error.detail["code"] == "run_active"
    assert queue.jobs == [("run_slides", str(job.id))]
    assert await _amounts(real_sessions, committed_user) == [-10]


async def test_runs_on_two_lectures_do_not_deadlock(
    real_sessions: Sessions, committed_user: User, queue: FakeQueue
):
    lectures = [await _add_lecture(real_sessions, committed_user) for _ in range(3)]

    await asyncio.gather(*(_start(real_sessions, lecture) for lecture in lectures))

    assert len(queue.jobs) == 3
    assert await _balance(real_sessions, committed_user) == 0


async def test_insufficient_credits_creates_no_run(
    real_sessions: Sessions,
    committed_user: User,
    queue: FakeQueue,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "COST_SLIDE_GENERATION", 31)
    lecture = await _add_lecture(real_sessions, committed_user)

    with pytest.raises(HTTPException) as error:
        await _start(real_sessions, lecture)

    assert error.value.status_code == 402
    assert queue.jobs == []
    assert await _run_count(real_sessions, committed_user) == 0
    assert await _balance(real_sessions, committed_user) == 30


@pytest.mark.parametrize(
    ("kind", "fields"),
    [
        (RunKind.OUTLINE, {}),
        (RunKind.SLIDES, {"outline_json": None}),
        (RunKind.IMAGE, {}),
        (RunKind.VIDEO, {}),
    ],
)
async def test_run_needs_previous_step(
    real_sessions: Sessions, committed_user: User, queue: FakeQueue, kind: RunKind, fields: dict
):
    lecture = await _add_lecture(real_sessions, committed_user, **fields)

    with pytest.raises(HTTPException) as error:
        await _start(real_sessions, lecture, kind=kind)

    assert error.value.status_code == 409
    assert error.value.detail["code"] == "not_ready"
    assert await _balance(real_sessions, committed_user) == 30


async def test_queue_failure_refunds_immediately(
    real_sessions: Sessions, committed_user: User, queue: FakeQueue
):
    lecture = await _add_lecture(real_sessions, committed_user)
    queue.broken = True

    with pytest.raises(HTTPException) as error:
        await _start(real_sessions, lecture)

    assert error.value.status_code == 503
    assert await _amounts(real_sessions, committed_user) == [-10, 10]
    assert await _balance(real_sessions, committed_user) == 30

    # Lần chạy lỗi không khóa bài: Redis sống lại thì chạy được ngay.
    queue.broken = False
    await _start(real_sessions, lecture)


@pytest.mark.parametrize("cost", [10, 1, 0])
async def test_failed_run_refunds_its_own_cost(
    worker_sessions: Sessions,
    committed_user: User,
    queue: FakeQueue,
    monkeypatch: pytest.MonkeyPatch,
    cost: int,
):
    monkeypatch.setattr(settings, "COST_SLIDE_GENERATION", cost)
    lecture = await _add_lecture(worker_sessions, committed_user)
    job = await _start(worker_sessions, lecture)

    @common.lecture_run
    async def broken_run(ctx: dict, job_id: str) -> str:
        raise RuntimeError("LLM returned garbage")

    with pytest.raises(RuntimeError):
        await broken_run({}, str(job.id))

    failed = await _get_run(worker_sessions, job.id)
    assert failed.status is LectureJobStatus.FAILED
    assert "garbage" not in failed.error_message
    assert await _amounts(worker_sessions, committed_user) == ([-cost, cost] if cost else [])
    assert [event for event, _ in queue.events] == ["failed"]
    async with worker_sessions() as session:
        unchanged = await session.get_one(Lecture, lecture.id)
    assert (unchanged.status, unchanged.outline_json) == (LectureStatus.OUTLINE_READY, OUTLINE)


async def test_timeout_refunds(
    worker_sessions: Sessions,
    committed_user: User,
    queue: FakeQueue,
    monkeypatch: pytest.MonkeyPatch,
):
    job = await _start(worker_sessions, await _add_lecture(worker_sessions, committed_user))
    monkeypatch.setattr(common, "RUN_TIMEOUT_SEC", 0.05)

    @common.lecture_run
    async def endless_run(ctx: dict, job_id: str) -> str:
        await asyncio.Event().wait()

    with pytest.raises(TimeoutError):
        await endless_run({}, str(job.id))

    failed = await _get_run(worker_sessions, job.id)
    assert (failed.status, failed.error_message) == (
        LectureJobStatus.FAILED,
        "Quá thời gian xử lý.",
    )
    assert await _balance(worker_sessions, committed_user) == 30


async def test_a_run_can_have_its_own_longer_deadline(
    worker_sessions: Sessions,
    committed_user: User,
    queue: FakeQueue,
    monkeypatch: pytest.MonkeyPatch,
):
    job = await _start(worker_sessions, await _add_lecture(worker_sessions, committed_user))
    monkeypatch.setattr(common, "RUN_TIMEOUT_SEC", 0.05)

    async def long_run(ctx: dict, job_id: str) -> str:
        await asyncio.sleep(0.3)
        return "done"

    assert await common.lecture_run(long_run, timeout_sec=30)({}, str(job.id)) == "done"


async def test_worker_shutdown_keeps_charge_so_arq_can_retry(
    worker_sessions: Sessions, committed_user: User, queue: FakeQueue
):
    job = await _start(worker_sessions, await _add_lecture(worker_sessions, committed_user))
    started = asyncio.Event()

    @common.lecture_run
    async def interrupted_run(ctx: dict, job_id: str) -> str:
        if ctx["job_try"] == 1:
            started.set()
            await asyncio.Event().wait()
        return "done"

    task = asyncio.create_task(interrupted_run({"job_try": 1}, str(job.id)))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert (await _get_run(worker_sessions, job.id)).status is LectureJobStatus.QUEUED
    assert await _balance(worker_sessions, committed_user) == 20
    assert await interrupted_run({"job_try": 2}, str(job.id)) == "done"


async def test_refunded_run_is_not_executed(
    worker_sessions: Sessions, committed_user: User, queue: FakeQueue
):
    job = await _start(worker_sessions, await _add_lecture(worker_sessions, committed_user))
    async with worker_sessions() as session:
        assert await runs.refund_failed_run(session, job_id=job.id, reason="Lỗi")
        assert not await runs.refund_failed_run(session, job_id=job.id, reason="Lỗi")

    @common.lecture_run
    async def free_run(ctx: dict, job_id: str) -> str:
        raise AssertionError("must not run")

    assert await free_run({}, str(job.id)) == "skipped"
    assert await _balance(worker_sessions, committed_user) == 30


def test_every_run_kind_is_registered_and_refundable():
    functions = {
        function.__qualname__: function
        for function in WorkerSettings.functions
        if function.__qualname__.startswith("run_")
    }
    assert set(functions) == {f"run_{kind.value}" for kind in RunKind}
    assert all(hasattr(function, "__wrapped__") for function in functions.values())
    assert WorkerSettings.job_timeout > common.VIDEO_RUN_TIMEOUT_SEC > common.RUN_TIMEOUT_SEC


async def test_daily_quota_counts_todays_successes_and_active_runs(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "DAILY_FREE_OUTLINE_RUNS", 2)
    user, other = (
        User(email=f"{uuid.uuid4()}@example.com", hashed_password="not-a-real-hash")
        for _ in range(2)
    )
    db_session.add_all([user, other])
    await db_session.flush()

    async def add_run(owner: User = user, **fields) -> None:
        fields = {"kind": RunKind.OUTLINE, "status": LectureJobStatus.COMPLETED} | fields
        lecture = Lecture(user_id=owner.id, title="Quang hợp")
        db_session.add(LectureJob(user_id=owner.id, lecture=lecture, **fields))
        await db_session.flush()

    async def left() -> int:
        return await free_runs_left(db_session, user_id=user.id, kind=RunKind.OUTLINE)

    await add_run(status=LectureJobStatus.FAILED)
    await add_run(status=LectureJobStatus.CANCELLED)
    await add_run(kind=RunKind.NARRATION)
    await add_run(owner=other)
    await add_run(created_at=datetime.now(UTC) - timedelta(days=1))
    assert await left() == 2

    await add_run()
    assert (await left(), cost_within_quota(await left())) == (1, 0)
    # Lần đang chạy giữ chỗ một lượt; nó lỗi hoặc bị dừng thì lượt được trả lại.
    await add_run(status=LectureJobStatus.QUEUED)
    assert (await left(), cost_within_quota(await left())) == (0, 1)
    await add_run()
    assert await left() == 0


async def test_last_free_run_is_used_once(
    real_sessions: Sessions,
    committed_user: User,
    queue: FakeQueue,
    monkeypatch: pytest.MonkeyPatch,
):
    """Bấm đề xuất dàn ý trên ba bài cùng lúc khi chỉ còn một lượt miễn phí."""
    monkeypatch.setattr(settings, "DAILY_FREE_OUTLINE_RUNS", 1)
    # Tài liệu không bắt buộc ở đây: bước kiểm tra nguồn đã có test riêng.
    monkeypatch.setattr(runs, "_missing_step", _nothing_missing)
    lectures = [await _add_lecture(real_sessions, committed_user) for _ in range(3)]

    jobs = await asyncio.gather(
        *(_start(real_sessions, lecture, kind=RunKind.OUTLINE) for lecture in lectures)
    )

    assert sorted(job.credit_cost for job in jobs) == [0, 1, 1]
    assert await _amounts(real_sessions, committed_user) == [-1, -1]


async def _nothing_missing(*_args: object) -> None:
    return None


async def test_estimate_shows_real_costs(
    client: httpx.AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "DAILY_FREE_OUTLINE_RUNS", 1)
    user = User(
        email=f"{uuid.uuid4()}@example.com",
        hashed_password="not-a-real-hash",
        daily_preview_count=4,
        preview_quota_date=datetime.now(UTC).date(),
    )
    slides = [
        {"slide_id": "waiting", "slide_number": 1, "title": "A", "image_hint": "Lá cây"},
        {"slide_id": "has-image", "slide_number": 2, "title": "B", "image_hint": "Lá cây"}
        | {"image_key": "a.png"},
        {"slide_id": "text-only", "slide_number": 3, "title": "C"},
    ]
    lecture = Lecture(user=user, title="Quang hợp", deck_json={"deck_title": "A", "slides": slides})
    lecture.jobs = [LectureJob(user=user, kind=RunKind.OUTLINE, status=LectureJobStatus.COMPLETED)]
    db_session.add(lecture)
    await db_session.commit()
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        response = await client.get(f"/api/v1/lectures/{lecture.id}/estimate")
    finally:
        app.dependency_overrides.pop(get_current_user)

    assert response.status_code == 200, response.text
    assert response.json() == {
        "outline_cost": 1,
        "slides_cost": 10,
        "slide_rewrite_cost": 1,
        "image_cost_per_slide": 2,
        "max_deck_slides": settings.MAX_DECK_SLIDES,
        "image_generation_enabled": True,
        "narration_cost": 0,
        "preview_cost": 0,
        "daily_free_remaining": {
            "curriculum_extractions": 5,
            "outline_runs": 0,
            "narration_runs": 10,
            "narration_previews": 26,
        },
        "missing_image_slide_ids": ["waiting"],
        "video_cost": 15,
        "video_update": None,
    }
