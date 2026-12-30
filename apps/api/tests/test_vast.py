"""Client Vast.ai: xin máy, gửi việc, xin lại khi mất máy. Không gọi Vast thật."""

import asyncio
import json
from collections.abc import Callable
from functools import partial

import httpx
import pytest

from app.core import vast
from app.core.temporary_errors import RemoteJobFailed
from app.core.vast import VastClient

WORKER = "https://8.8.8.8:41000"
READY = {"url": WORKER, "endpoint": "lecture-tts", "reqnum": 1, "signature": "ký", "request_idx": 7}
WAITING = {"request_idx": 7, "status": "loading"}


class FakeVast:
    """Bộ chia việc và worker giả: trả lần lượt các câu trả lời, câu cuối lặp mãi."""

    def __init__(self, routes: list, results: list | None = None) -> None:
        self.routes = routes
        self.results = results or [{"ok": True}]
        self.route_calls: list[dict] = []
        self.jobs: list[dict] = []
        self.key_lookups = 0

    @staticmethod
    def _next(answers: list) -> object:
        return answers.pop(0) if len(answers) > 1 else answers[0]

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v0/endptjobs/":
            assert request.headers["authorization"] == "Bearer account-key"
            self.key_lookups += 1
            row = {"endpoint_name": "lecture-tts", "api_key": f"endpoint-key-{self.key_lookups}"}
            return httpx.Response(200, json={"success": True, "results": [row]})
        if request.url.path == "/route/":
            self.route_calls.append(json.loads(request.content))
            answer = self._next(self.routes)
        else:
            assert str(request.url) == f"{WORKER}/run"
            self.jobs.append(json.loads(request.content))
            answer = self._next(self.results)
            answer = {"result": answer} if isinstance(answer, (dict, list)) else answer
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, int):
            return httpx.Response(answer)
        if answer == "treo":
            await asyncio.sleep(60)
        return httpx.Response(200, json=answer)


@pytest.fixture
def delays(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Không ngủ thật giữa các lần hỏi, chỉ ghi lại lần thứ mấy."""
    pauses: list[int] = []

    async def pause(attempt: int) -> None:
        pauses.append(attempt)
        await asyncio.sleep(0.001)

    monkeypatch.setattr(vast, "_pause", pause)
    return pauses


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch, delays: list[int]) -> Callable[[FakeVast], None]:
    async def no_certificate(_client: httpx.AsyncClient) -> bool:
        return True

    monkeypatch.setattr(vast, "_endpoint_keys", {})
    monkeypatch.setattr(vast, "_worker_ssl_context", no_certificate)

    def install(fake: FakeVast) -> None:
        client = partial(httpx.AsyncClient, transport=httpx.MockTransport(fake))
        monkeypatch.setattr(vast.httpx, "AsyncClient", client)

    return install


async def _run(timeout_sec: float = 5.0) -> dict:
    client = VastClient("lecture-tts", "account-key")
    return await client.run_and_wait({"text": "Chào"}, timeout_sec=timeout_sec)


async def test_job_goes_straight_to_the_assigned_worker(serve) -> None:
    fake = FakeVast([READY])
    serve(fake)

    assert await _run() == {"ok": True}
    assert fake.jobs == [{"auth_data": READY, "session_id": None, "payload": {"text": "Chào"}}]
    [route] = fake.route_calls
    assert (route["endpoint"], route["api_key"]) == ("lecture-tts", "endpoint-key-1")


async def test_waits_in_the_same_place_until_a_worker_wakes_up(serve, delays) -> None:
    fake = FakeVast([WAITING, WAITING, READY])
    serve(fake)

    assert await _run() == {"ok": True}
    assert [call["request_idx"] for call in fake.route_calls] == [0, 7, 7]
    assert delays == [1, 2]


async def test_endpoint_key_is_looked_up_once(serve) -> None:
    fake = FakeVast([READY])
    serve(fake)
    await _run()
    await _run()
    assert fake.key_lookups == 1


async def test_key_is_looked_up_again_after_the_endpoint_is_recreated(serve) -> None:
    fake = FakeVast([401, READY])
    serve(fake)

    with pytest.raises(httpx.HTTPStatusError):
        await _run()
    assert await _run() == {"ok": True}
    assert fake.key_lookups == 2


async def test_unknown_endpoint_is_named(serve) -> None:
    serve(FakeVast([READY]))
    with pytest.raises(RuntimeError, match="lecture-ocr"):
        await VastClient("lecture-ocr", "account-key").run_and_wait({})


@pytest.mark.parametrize(
    "failure", [429, 503, httpx.ConnectError("down"), httpx.RemoteProtocolError("closed")]
)
async def test_lost_worker_is_replaced(serve, failure: int | Exception) -> None:
    fake = FakeVast([READY], [failure, {"ok": True}])
    serve(fake)

    assert await _run() == {"ok": True}
    assert len(fake.jobs) == 2
    assert [call["request_idx"] for call in fake.route_calls] == [0, 0]  # xin chỗ mới


@pytest.mark.parametrize("failure", [500, {"error": "Unknown voice 'x'."}, [1]])
async def test_failed_job_is_not_sent_again(serve, failure: object) -> None:
    fake = FakeVast([READY], [failure])
    serve(fake)

    with pytest.raises(RemoteJobFailed):
        await _run()
    assert len(fake.jobs) == 1


@pytest.mark.parametrize("fake", [FakeVast([WAITING]), FakeVast([READY], ["treo"])])
async def test_stops_at_the_deadline(serve, fake: FakeVast) -> None:
    serve(fake)
    async with asyncio.timeout(5):
        with pytest.raises(TimeoutError, match="lecture-tts did not finish"):
            await _run(timeout_sec=0.5)


@pytest.mark.parametrize(
    "url", ["http://8.8.8.8:41000", "https://10.0.0.5:80", "https://vast.test"]
)
async def test_material_is_only_sent_to_a_public_https_worker(serve, url: str) -> None:
    fake = FakeVast([READY | {"url": url}])
    serve(fake)

    with pytest.raises(RemoteJobFailed, match="address"):
        await _run()
    assert fake.jobs == []


async def test_pauses_grow_up_to_the_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []

    async def sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr(vast.asyncio, "sleep", sleep)
    monkeypatch.setattr(vast.random, "uniform", lambda _low, high: high)
    for attempt in (1, 2, 3, 4, 500):
        await vast._pause(attempt)
    assert slept == [1.0, 2.0, 4.0, 5.0, 5.0]
