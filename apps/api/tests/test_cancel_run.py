"""Dừng một lần chạy (PR-FLOW-11)."""

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import get_db
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import routes_lecture, runs
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.main import app
from app.workers import common
from app.workers.runs import outline as outline_worker
from tests.conftest import auth_headers

Sessions = async_sessionmaker[AsyncSession]
LECTURES = "/api/v1/lectures"
OLD_OUTLINE = [{"title": "Cũ", "minutes": 45, "slide_count": 5}]


class Events:
    """Thay cho Redis: ghi lại hàng đợi và sự kiện."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, dict]] = []
        self.broken = False

    async def enqueue_job(self, name: str, job_id: str, *, _job_id: str) -> None: ...

    async def publish(self, lecture_id: str, event: str, data: dict) -> None:
        if self.broken:
            raise ConnectionError("Redis is down")
        self.sent.append((event, data))

    def named(self, name: str) -> list[dict]:
        return [data for event, data in self.sent if event == name]


@pytest.fixture
def events(monkeypatch: pytest.MonkeyPatch) -> Events:
    fake = Events()

    async def get_pool() -> Events:
        return fake

    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    monkeypatch.setattr(runs, "publish_lecture_event", fake.publish)
    monkeypatch.setattr(common, "publish_lecture_event", fake.publish)
    return fake


@pytest.fixture
def sessions(monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions) -> Sessions:
    monkeypatch.setattr(common, "AsyncSessionLocal", real_sessions)
    monkeypatch.setattr(outline_worker, "AsyncSessionLocal", real_sessions)
    return real_sessions


@pytest.fixture
async def api(sessions: Sessions, committed_user: User):
    """API với phiên DB thật, để các yêu cầu đồng thời khóa dòng của nhau."""

    async def real_db():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = real_db
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers=auth_headers(committed_user),
    ) as http:
        yield http
    app.dependency_overrides.pop(get_db)


async def _lecture(sessions: Sessions, user: User) -> Lecture:
    lecture = Lecture(
        user_id=user.id,
        title="Quang hợp",
        status=LectureStatus.OUTLINE_READY,
        outline_json=OLD_OUTLINE,
    )
    async with sessions() as db:
        db.add(lecture)
        await db.commit()
    return lecture


async def _start(sessions: Sessions, lecture: Lecture, cost: int = 10) -> LectureJob:
    async with sessions() as db:
        # SLIDES chỉ cần dàn ý; test worker vẫn chạy được run_outline với lần chạy này.
        return await runs.start_run(db, lecture_id=lecture.id, kind=RunKind.SLIDES, cost=cost)


async def _set_status(sessions: Sessions, job: LectureJob, status: LectureJobStatus) -> None:
    async with sessions() as db:
        (await db.get_one(LectureJob, job.id)).status = status
        await db.commit()


async def _cancel(api: httpx.AsyncClient, lecture: Lecture, job: LectureJob) -> httpx.Response:
    return await api.post(f"{LECTURES}/{lecture.id}/runs/{job.id}/cancel")


async def _state(sessions: Sessions, job: LectureJob) -> tuple[LectureJobStatus, int, list[int]]:
    """Trạng thái lần chạy, số dư và các giao dịch của nó."""
    async with sessions() as db:
        status = (await db.get_one(LectureJob, job.id)).status
        balance = (await db.get_one(User, job.user_id)).credit_balance
        amounts = await db.scalars(
            select(CreditTransaction.amount)
            .where(CreditTransaction.lecture_job_id == job.id)
            .order_by(CreditTransaction.created_at)
        )
        return status, balance, list(amounts.all())


async def test_cancel_queued_twice_at_once_refunds_once(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User, events: Events
):
    lecture = await _lecture(sessions, committed_user)
    job = await _start(sessions, lecture)

    responses = await asyncio.gather(_cancel(api, lecture, job), _cancel(api, lecture, job))

    assert [r.status_code for r in responses] == [200, 200]
    assert {r.json()["status"] for r in responses} == {"cancelled"}
    # Cả hai lần bấm đều báo đúng số đã hoàn, không phải lần sau báo 0.
    assert [r.json()["refunded_credits"] for r in responses] == [10, 10]
    assert await _state(sessions, job) == (LectureJobStatus.CANCELLED, 30, [-10, 10])
    assert events.named("cancelled") == [
        {"job_id": str(job.id), "kind": "slides", "status": "cancelled", "refunded": 10}
    ]


async def test_cancel_started_run_keeps_charge(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User, events: Events
):
    lecture = await _lecture(sessions, committed_user)
    job = await _start(sessions, lecture)
    await _set_status(sessions, job, LectureJobStatus.PLANNING)

    response = await _cancel(api, lecture, job)

    assert response.status_code == 200, response.text
    assert response.json()["refunded_credits"] == 0
    assert await _state(sessions, job) == (LectureJobStatus.CANCELLED, 20, [-10])
    assert events.named("cancelled")[0]["refunded"] == 0


@pytest.mark.parametrize("status", [LectureJobStatus.COMPLETED, LectureJobStatus.FAILED])
async def test_cancel_finished_run_changes_nothing(
    api: httpx.AsyncClient,
    sessions: Sessions,
    committed_user: User,
    events: Events,
    status: LectureJobStatus,
):
    lecture = await _lecture(sessions, committed_user)
    job = await _start(sessions, lecture)
    await _set_status(sessions, job, status)

    response = await _cancel(api, lecture, job)

    assert response.json()["status"] == status.value
    assert await _state(sessions, job) == (status, 20, [-10])
    assert events.named("cancelled") == []


async def test_cancel_checks_owner_and_lecture(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User, events: Events
):
    lecture = await _lecture(sessions, committed_user)
    other_lecture = await _lecture(sessions, committed_user)
    job = await _start(sessions, lecture)
    stranger = User(email=f"{uuid.uuid4()}@example.com", hashed_password="x", credit_balance=0)
    async with sessions() as db:
        db.add(stranger)
        await db.commit()

    try:
        response = await api.post(
            f"{LECTURES}/{lecture.id}/runs/{job.id}/cancel", headers=auth_headers(stranger)
        )
        assert response.status_code == 404
        assert (await _cancel(api, other_lecture, job)).status_code == 404
    finally:
        async with sessions() as db:
            await db.delete(await db.get_one(User, stranger.id))
            await db.commit()

    assert await _state(sessions, job) == (LectureJobStatus.QUEUED, 20, [-10])


async def test_can_run_again_right_after_cancel(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User, events: Events
):
    lecture = await _lecture(sessions, committed_user)
    old = await _start(sessions, lecture)
    await _cancel(api, lecture, old)

    new = await _start(sessions, lecture)

    # Job cũ còn trong hàng đợi ARQ thì bị bỏ qua, không đụng tới job mới.
    assert await outline_worker.run_outline({}, str(old.id)) == "skipped"
    assert await _state(sessions, new) == (LectureJobStatus.QUEUED, 20, [-10])


async def test_redis_failure_does_not_block_cancel(
    api: httpx.AsyncClient, sessions: Sessions, committed_user: User, events: Events
):
    lecture = await _lecture(sessions, committed_user)
    job = await _start(sessions, lecture)
    events.broken = True

    assert (await _cancel(api, lecture, job)).status_code == 200
    assert await _state(sessions, job) == (LectureJobStatus.CANCELLED, 30, [-10, 10])


@pytest.mark.parametrize("cancel_first", [True, False])
async def test_cancel_racing_the_final_write_has_one_winner(
    sessions: Sessions, committed_user: User, events: Events, cancel_first: bool
):
    lecture = await _lecture(sessions, committed_user)
    job = await _start(sessions, lecture)
    await _set_status(sessions, job, LectureJobStatus.PLANNING)

    async def save(_: AsyncSession, job: LectureJob, lecture: Lecture) -> None:
        # Giữ khóa một lúc để bên kia chắc chắn phải chờ.
        await asyncio.sleep(0.1)
        lecture.outline_json = []

    async def cancel() -> None:
        async with sessions() as db:
            await runs.cancel_run(db, lecture_id=lecture.id, job_id=job.id)

    async def late(step) -> Any:
        await asyncio.sleep(0.03)
        return await step

    finish = common.finish_run(job.id, save)
    if cancel_first:
        # Giữ dòng job để cả hai xếp hàng đúng thứ tự.
        async with sessions() as holder:
            await holder.scalar(
                select(LectureJob.id).where(LectureJob.id == job.id).with_for_update()
            )
            tasks = asyncio.gather(cancel(), late(finish))
            await asyncio.sleep(0.1)
            await holder.commit()
        _, finished = await tasks
    else:
        finished, _ = await asyncio.gather(finish, late(cancel()))

    async with sessions() as db:
        saved = await db.get_one(Lecture, lecture.id)
    state = await _state(sessions, job)
    if cancel_first:
        assert not finished
        assert state == (LectureJobStatus.CANCELLED, 20, [-10])
        assert (saved.outline_json, saved.content_version) == (OLD_OUTLINE, 1)
    else:
        assert finished
        assert state == (LectureJobStatus.COMPLETED, 20, [-10])
        assert (saved.outline_json, saved.content_version) == ([], 2)
        assert events.named("cancelled") == []


async def _cancel_directly(sessions: Sessions, job: LectureJob) -> None:
    async with sessions() as db:
        await runs.cancel_run(db, lecture_id=job.lecture_id, job_id=job.id)


async def test_stopped_before_first_stage_never_calls_the_llm(
    sessions: Sessions, committed_user: User, events: Events, monkeypatch: pytest.MonkeyPatch
):
    """Dừng ngay sau khi worker đã nhận job: update_progress đầu tiên phải chặn lại."""
    job = await _start(sessions, await _lecture(sessions, committed_user))
    touch = common._touch_run

    async def touch_then_cancel(job_id: uuid.UUID) -> bool:
        alive = await touch(job_id)
        await _cancel_directly(sessions, job)
        return alive

    async def never(self: LectureComposer, **kwargs: Any) -> None:
        raise AssertionError("LLM được gọi sau khi đã dừng")

    monkeypatch.setattr(common, "_touch_run", touch_then_cancel)
    monkeypatch.setattr(LectureComposer, "propose_outline", never)

    assert await outline_worker.run_outline({}, str(job.id)) == "stopped"
    assert await _state(sessions, job) == (LectureJobStatus.CANCELLED, 30, [-10, 10])
    assert events.named("progress") == []


async def test_heartbeat_aborts_a_long_wait(
    sessions: Sessions, committed_user: User, events: Events, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(common, "HEARTBEAT_SEC", 0.05)
    lecture = await _lecture(sessions, committed_user)
    job = await _start(sessions, lecture)
    aborted = asyncio.Event()

    async def hang(self: LectureComposer, **kwargs: Any) -> None:
        await _cancel_directly(sessions, job)
        try:
            await asyncio.Event().wait()
        finally:
            aborted.set()

    monkeypatch.setattr(LectureComposer, "propose_outline", hang)

    async with asyncio.timeout(5):
        assert await outline_worker.run_outline({}, str(job.id)) == "stopped"

    assert aborted.is_set()
    assert await _state(sessions, job) == (LectureJobStatus.CANCELLED, 20, [-10])
    assert events.named("failed") == []
    # Việc hủy không được lan sang task của worker.
    assert asyncio.current_task().cancelling() == 0


async def test_heartbeat_leaves_a_completed_run_alone(
    sessions: Sessions, committed_user: User, events: Events, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(common, "HEARTBEAT_SEC", 0.02)
    job = await _start(sessions, await _lecture(sessions, committed_user))

    async def nothing(*args: Any) -> None: ...

    @common.lecture_run
    async def slow_after_saving(ctx: dict, job_id: str) -> str:
        await common.finish_run(uuid.UUID(job_id), nothing)
        await asyncio.sleep(0.2)
        return "completed"

    assert await slow_after_saving({}, str(job.id)) == "completed"


async def test_error_after_cancel_does_not_refund(
    sessions: Sessions, committed_user: User, events: Events, monkeypatch: pytest.MonkeyPatch
):
    job = await _start(sessions, await _lecture(sessions, committed_user))

    async def broken(self: LectureComposer, **kwargs: Any) -> None:
        await _cancel_directly(sessions, job)
        raise RuntimeError("LLM hỏng")

    monkeypatch.setattr(LectureComposer, "propose_outline", broken)

    with pytest.raises(RuntimeError):
        await outline_worker.run_outline({}, str(job.id))
    assert await _state(sessions, job) == (LectureJobStatus.CANCELLED, 20, [-10])


# Im lặng, hoặc chỉ còn sự kiện của lần chạy khác trên cùng kênh.
@pytest.mark.parametrize("tick", [None, {"event": "progress", "data": {"job_id": "khác"}}])
@pytest.mark.parametrize("status", [LectureJobStatus.CANCELLED, LectureJobStatus.COMPLETED])
async def test_stream_closes_when_end_event_was_lost(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
    status: LectureJobStatus,
    tick: dict | None,
):
    lecture = Lecture(user_id=normal_user.id, title="Quang hợp")
    job = LectureJob(user_id=normal_user.id, lecture=lecture, kind=RunKind.OUTLINE)
    db_session.add(job)
    await db_session.commit()
    db_session.expunge_all()

    @asynccontextmanager
    async def subscription(lecture_id: str):
        async def listen():
            yield None
            # Lần chạy kết thúc nhưng Redis không chuyển được sự kiện.
            (await db_session.get_one(LectureJob, job.id)).status = status
            await db_session.commit()
            db_session.expunge_all()
            # Có giới hạn, để thiếu chốt thì test đỏ chứ không treo. Các nhịp dày hơn
            # FINISH_CHECK_SEC: sự kiện lạ tới liên tục vẫn không được hoãn việc kiểm tra mãi.
            for _ in range(10):
                await asyncio.sleep(0.02)
                yield tick

        yield listen()

    @asynccontextmanager
    async def snapshot_session():
        yield db_session
        db_session.expunge_all()

    monkeypatch.setattr(routes_lecture, "lecture_subscription", subscription)
    monkeypatch.setattr(routes_lecture, "AsyncSessionLocal", snapshot_session)
    monkeypatch.setattr(routes_lecture, "FINISH_CHECK_SEC", 0.05)
    token = user_headers["Authorization"].split()[1]

    async with asyncio.timeout(5):
        response = await client.get(f"{LECTURES}/{lecture.id}/stream?token={token}")

    first, ping, last = response.text.removesuffix("\n\n").split("\n\n")
    assert ping == ": ping"
    for chunk, active in ((first, True), (last, False)):
        name, data = chunk.split("\n")
        assert name == "event: snapshot"
        assert (json.loads(data.removeprefix("data: "))["active_run"] is not None) == active
