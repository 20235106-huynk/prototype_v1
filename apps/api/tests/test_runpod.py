"""Client Runpod: hủy job bị bỏ dở và thử lại khi hỏi trạng thái. Không gọi Runpod thật."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from functools import partial

import anyio
import httpx
import pytest

from app.core import runpod
from app.core.runpod import RunpodQueueClient

Handler = Callable[[httpx.Request], Awaitable[httpx.Response]]
# Hạn cho các test xem điều gì xảy ra khi hết hạn. Hạn tính cả lúc gửi job và hỏi lần đầu, nên phải
# đủ dài để máy CI chậm vẫn kịp hai bước đó.
DEADLINE_SEC = 1.0


class FakeRunpod:
    """Endpoint giả: trả lần lượt các câu trả lời cho /status, câu cuối lặp mãi."""

    def __init__(self, *statuses: str | int | Exception) -> None:
        self.statuses = list(statuses) or ["IN_PROGRESS"]
        self.calls: list[str] = []
        self.polled = asyncio.Event()
        self.submitted: dict = {}

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        action = request.url.path.split("/")[3]
        self.calls.append(action)
        if action == "run":
            self.submitted = json.loads(request.content)
            return httpx.Response(200, json={"id": "job-1", "status": "IN_QUEUE"})
        if action == "cancel":
            return httpx.Response(200, json={"id": "job-1", "status": "CANCELLED"})
        self.polled.set()
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        if isinstance(status, Exception):
            raise status
        if isinstance(status, int):
            return httpx.Response(status)
        return httpx.Response(200, json={"status": status, "output": {"ok": True}})


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch) -> Callable[[Handler], None]:
    def install(handler: Handler) -> None:
        transport = httpx.MockTransport(handler)
        client = partial(httpx.AsyncClient, transport=transport)
        monkeypatch.setattr(runpod.httpx, "AsyncClient", client)

    return install


async def _run(**options: float) -> dict:
    client = RunpodQueueClient("https://runpod.test/v2/endpoint", "test-key")
    return await client.run_and_wait({}, **{"poll_interval_sec": 0.001, **options})


async def test_returns_output_without_cancelling(serve) -> None:
    fake = FakeRunpod("IN_PROGRESS", "COMPLETED")
    serve(fake)

    assert await _run() == {"ok": True}
    assert fake.calls == ["run", "status", "status"]


@pytest.mark.parametrize("state", ["FAILED", "CANCELLED", "TIMED_OUT"])
async def test_finished_job_is_not_cancelled(serve, state: str) -> None:
    fake = FakeRunpod(state)
    serve(fake)

    with pytest.raises(RuntimeError, match=state):
        await _run()
    assert "cancel" not in fake.calls


async def test_timeout_cancels_the_job(serve) -> None:
    fake = FakeRunpod()
    serve(fake)

    with pytest.raises(TimeoutError, match="job-1 timed out"):
        await _run(timeout_sec=DEADLINE_SEC)
    assert fake.calls[-1] == "cancel"


async def test_cancelled_task_cancels_the_job(serve) -> None:
    fake = FakeRunpod()
    serve(fake)
    task = asyncio.create_task(_run())
    await fake.polled.wait()

    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task
    assert fake.calls[-1] == "cancel"


async def test_cancelled_anyio_scope_still_sends_cancel(serve) -> None:
    # Starlette hủy bằng cancel scope của anyio: mọi await sau đó đều bị hủy tiếp nếu không che.
    fake = FakeRunpod()
    serve(fake)

    async with anyio.create_task_group() as group:
        group.start_soon(_run)
        await fake.polled.wait()
        group.cancel_scope.cancel()

    assert fake.calls[-1] == "cancel"


@pytest.mark.parametrize("broken", ["error response", "no response"])
async def test_failed_cancel_keeps_the_original_error(serve, monkeypatch, broken: str) -> None:
    monkeypatch.setattr(runpod, "CANCEL_TIMEOUT_SEC", 0.05)
    fake = FakeRunpod()

    async def handler(request: httpx.Request) -> httpx.Response:
        if "/cancel/" not in request.url.path:
            return await fake(request)
        if broken == "no response":
            await asyncio.sleep(60)
        return httpx.Response(500)

    serve(handler)

    async with asyncio.timeout(5):
        with pytest.raises(TimeoutError, match="job-1 timed out"):
            await _run(timeout_sec=DEADLINE_SEC)


@pytest.mark.parametrize(
    "failure", [429, 502, 503, 504, httpx.ConnectError("down"), httpx.ReadTimeout("slow")]
)
async def test_temporary_status_error_is_retried(serve, failure: int | Exception) -> None:
    fake = FakeRunpod(failure, failure, "COMPLETED")
    serve(fake)

    assert await _run() == {"ok": True}
    assert fake.calls == ["run", "status", "status", "status"]


@pytest.mark.parametrize("code", [401, 404, 500])
async def test_other_status_error_cancels_without_retry(serve, code: int) -> None:
    fake = FakeRunpod(code)
    serve(fake)

    with pytest.raises(httpx.HTTPStatusError):
        await _run()
    assert fake.calls == ["run", "status", "cancel"]


async def test_retry_delay_grows_and_resets(serve, monkeypatch) -> None:
    fake = FakeRunpod(429, 429, 429, "IN_PROGRESS", 429, "COMPLETED")
    serve(fake)
    delays: list[float] = []

    async def sleep(seconds: float) -> None:
        delays.append(seconds)

    monkeypatch.setattr(runpod.asyncio, "sleep", sleep)
    monkeypatch.setattr(runpod.random, "uniform", lambda low, high: 1.0)
    monkeypatch.setattr(runpod, "MAX_RETRY_DELAY_SEC", 7.0)

    await _run(poll_interval_sec=2.0)

    assert delays == [4.0, 7.0, 7.0, 2.0, 4.0]


async def test_retries_stop_at_the_deadline(serve) -> None:
    fake = FakeRunpod(503)
    serve(fake)

    # Lần chờ sau (5 giây trở lên) dài hơn hạn: phải dừng ở hạn, không ngủ cho hết.
    async with asyncio.timeout(5):
        with pytest.raises(TimeoutError, match="job-1 timed out"):
            await _run(poll_interval_sec=10, timeout_sec=DEADLINE_SEC)
    assert fake.calls == ["run", "status", "status", "cancel"]


async def test_retry_delay_never_exceeds_the_cap(serve, monkeypatch) -> None:
    fake = FakeRunpod(429, 429, 429, 429, "COMPLETED")
    serve(fake)
    delays: list[float] = []

    async def sleep(seconds: float) -> None:
        delays.append(seconds)

    monkeypatch.setattr(runpod.asyncio, "sleep", sleep)
    monkeypatch.setattr(runpod.random, "uniform", lambda low, high: high)

    await _run(poll_interval_sec=2.0)

    assert delays == [4.0, 8.0, 10.0, 10.0]


@pytest.mark.parametrize("state", ["COMPLETED", "FAILED"])
async def test_job_finished_during_the_last_wait_is_not_lost(serve, state: str) -> None:
    fake = FakeRunpod(503, state)
    serve(fake)
    options = {"poll_interval_sec": 10, "timeout_sec": DEADLINE_SEC}

    if state == "COMPLETED":
        assert await _run(**options) == {"ok": True}
    else:
        with pytest.raises(RuntimeError, match=state):
            await _run(**options)
    assert fake.calls == ["run", "status", "status"]


async def test_hanging_status_stops_at_the_deadline(serve, monkeypatch) -> None:
    monkeypatch.setattr(runpod, "FINAL_STATUS_TIMEOUT_SEC", 0.5)
    fake = FakeRunpod()

    async def handler(request: httpx.Request) -> httpx.Response:
        response = await fake(request)
        if "/status/" in request.url.path:
            await asyncio.sleep(60)
        return response

    serve(handler)

    async with asyncio.timeout(5):
        with pytest.raises(TimeoutError, match="job-1 timed out"):
            await _run(timeout_sec=DEADLINE_SEC)
    assert fake.calls == ["run", "status", "status", "cancel"]


async def test_cancel_during_the_last_check_cancels_the_job(serve) -> None:
    fake = FakeRunpod()
    last_check = asyncio.Event()

    async def handler(request: httpx.Request) -> httpx.Response:
        response = await fake(request)
        if "/status/" in request.url.path:
            if fake.calls.count("status") > 1:
                last_check.set()
            await asyncio.sleep(60)
        return response

    serve(handler)
    task = asyncio.create_task(_run(timeout_sec=DEADLINE_SEC))
    async with asyncio.timeout(5):
        await last_check.wait()

    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task
    assert fake.calls[-1] == "cancel"


async def test_non_json_status_is_retried(serve) -> None:
    fake = FakeRunpod("COMPLETED")
    replies = [httpx.Response(200, text="<html>Bad gateway</html>")]

    async def handler(request: httpx.Request) -> httpx.Response:
        response = await fake(request)
        if "/status/" in request.url.path and replies:
            return replies.pop()
        return response

    serve(handler)

    assert await _run() == {"ok": True}
    assert fake.calls == ["run", "status", "status"]


@pytest.mark.parametrize(
    ("timeout_sec", "execution_ms", "ttl_ms"), [(300, 300_000, 360_000), (1, 5_000, 61_000)]
)
async def test_submit_limits_how_long_the_job_may_live(
    serve, timeout_sec: float, execution_ms: int, ttl_ms: int
) -> None:
    fake = FakeRunpod("COMPLETED")
    serve(fake)

    await _run(timeout_sec=timeout_sec)

    assert fake.submitted == {
        "input": {},
        "policy": {"executionTimeout": execution_ms, "ttl": ttl_ms},
    }


@pytest.mark.parametrize("failure", [503, httpx.ConnectError("down")])
async def test_submit_is_never_retried(serve, failure: int | Exception) -> None:
    calls: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if isinstance(failure, Exception):
            raise failure
        return httpx.Response(failure)

    serve(handler)

    with pytest.raises(httpx.HTTPError):
        await _run()
    assert len(calls) == 1
