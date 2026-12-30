"""Client của máy GPU thuê trên Vast.ai: tìm máy, gửi việc, gửi lại khi mất kết nối."""

import asyncio
import json
from collections.abc import Callable
from functools import partial

import httpx
import pytest

from app.core import vast
from app.core.temporary_errors import RemoteJobFailed
from app.core.vast import GpuMachineOff, VastClient

READY = {
    "actual_status": "running",
    "public_ipaddr": "8.8.8.8 ",
    "ports": {"3001/tcp": [{"HostPort": "41001"}], "3002/tcp": [{"HostPort": "41002"}]},
}
LOADING = {"actual_status": "loading", "public_ipaddr": None, "ports": None}


class FakeVast:
    """Trang quản lý và máy GPU giả: trả lần lượt các câu trả lời, câu cuối lặp mãi."""

    def __init__(self, machines: list, results: list | None = None) -> None:
        self.machines = machines
        self.results = results or [{"ok": True}]
        self.lookups = 0
        self.jobs: list[httpx.Request] = []

    @staticmethod
    def _next(answers: list) -> object:
        return answers.pop(0) if len(answers) > 1 else answers[0]

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "console.vast.ai":
            assert request.headers["authorization"] == "Bearer account-key"
            assert json.loads(request.url.params["select_filters"]) == {
                "label": {"eq": "lecture-gpu"}
            }
            self.lookups += 1
            answer = self._next(self.machines)
            if isinstance(answer, dict):
                answer = {"instances": [answer]}
            elif answer is None:
                answer = {"instances": []}
        else:
            self.jobs.append(request)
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

    monkeypatch.setattr(vast, "_machine_ssl_context", no_certificate)

    def install(fake: FakeVast) -> None:
        client = partial(httpx.AsyncClient, transport=httpx.MockTransport(fake))
        monkeypatch.setattr(vast.httpx, "AsyncClient", client)

    return install


async def _run(service: str = "tts", timeout_sec: float = 5.0) -> dict:
    client = VastClient(service, "account-key")
    return await client.run_and_wait({"text": "Chào"}, timeout_sec=timeout_sec)


@pytest.mark.parametrize(("service", "port"), [("tts", 41001), ("ocr", 41002)])
async def test_each_service_has_its_own_port(serve, service: str, port: int) -> None:
    fake = FakeVast([READY])
    serve(fake)

    assert await _run(service) == {"ok": True}
    [job] = fake.jobs
    assert str(job.url) == f"https://8.8.8.8:{port}/"
    assert json.loads(job.content) == {"text": "Chào"}


async def test_account_key_is_never_sent_to_the_machine(serve) -> None:
    fake = FakeVast([READY])
    serve(fake)
    await _run()
    await _run()

    first, second = (job.headers["authorization"] for job in fake.jobs)
    assert first == second
    assert first.startswith("Bearer ") and "account-key" not in first


async def test_waits_while_the_machine_starts(serve, delays) -> None:
    fake = FakeVast([LOADING, LOADING, READY], [httpx.ConnectError("down"), 503, {"ok": True}])
    serve(fake)

    assert await _run() == {"ok": True}
    assert delays == [1, 2, 3, 4]


async def test_machine_that_is_off_is_reported_at_once(serve, delays) -> None:
    serve(FakeVast([None]))
    with pytest.raises(GpuMachineOff, match="gpu-up"):
        await _run()
    assert delays == []


async def test_job_is_sent_again_after_a_lost_connection(serve) -> None:
    fake = FakeVast([READY, 503, READY], [httpx.RemoteProtocolError("closed"), {"ok": True}])
    serve(fake)

    assert await _run() == {"ok": True}
    assert (len(fake.jobs), fake.lookups) == (2, 3)


async def test_machine_returned_during_a_job_is_reported(serve) -> None:
    serve(FakeVast([READY, None], [httpx.ReadError("gone")]))
    with pytest.raises(GpuMachineOff):
        await _run()


async def test_wrong_account_key_is_not_retried(serve, delays) -> None:
    serve(FakeVast([401]))
    with pytest.raises(httpx.HTTPStatusError):
        await _run()
    assert delays == []


@pytest.mark.parametrize("failure", [500, {"error": "Unknown voice 'x'."}, [1]])
async def test_failed_job_is_not_sent_again(serve, failure: object) -> None:
    fake = FakeVast([READY], [failure])
    serve(fake)

    with pytest.raises(RemoteJobFailed):
        await _run()
    assert len(fake.jobs) == 1


@pytest.mark.parametrize("fake", [FakeVast([LOADING]), FakeVast([READY], ["treo"])])
async def test_stops_at_the_deadline(serve, fake: FakeVast) -> None:
    serve(fake)
    async with asyncio.timeout(5):
        with pytest.raises(TimeoutError, match="did not finish"):
            await _run(timeout_sec=0.5)


async def test_material_is_only_sent_to_a_public_address(serve) -> None:
    fake = FakeVast([READY | {"public_ipaddr": "10.0.0.5"}])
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
