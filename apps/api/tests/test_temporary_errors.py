"""Phân loại lỗi tạm thời, thử với đúng exception mà thư viện ném ra khi máy chủ có sự cố."""

import asyncio
from collections.abc import AsyncGenerator, Awaitable, Callable

import httpx
import pytest
from botocore.config import Config
from openai import AsyncOpenAI
from pydantic import ValidationError

from app.core import storage
from app.core.config import settings
from app.core.storage import S3StorageProvider
from app.core.temporary_errors import RemoteJobTimedOut, is_temporary
from app.domains.lectures.schemas import OutlineSection

WAIT_SEC = 0.5
# Hứa gửi 100 byte nhưng mới gửi một phần đã đóng kết nối.
CUT_OFF = b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\ndata: "

Serve = Callable[[bytes | None], Awaitable[str]]


@pytest.fixture
async def serve() -> AsyncGenerator[Serve, None]:
    """Máy chủ HTTP trả đúng các byte đã cho rồi đóng kết nối; None là không trả lời."""
    servers: list[asyncio.Server] = []
    finished = asyncio.Event()

    async def start(reply: bytes | None) -> str:
        async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            head = (await reader.readuntil(b"\r\n\r\n")).decode().lower()
            for line in head.splitlines():
                if line.startswith("content-length:"):
                    await reader.readexactly(int(line.split(":")[1]))
            if reply is None:
                await finished.wait()
            else:
                writer.write(reply)
                await writer.drain()
            writer.close()

        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        servers.append(server)
        return f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"

    yield start
    finished.set()
    for server in servers:
        server.close()


async def _call_llm(url: str) -> None:
    async with AsyncOpenAI(base_url=url, api_key="test", max_retries=0, timeout=WAIT_SEC) as client:
        stream = await client.chat.completions.create(
            model="test", messages=[{"role": "user", "content": "?"}], stream=True
        )
        async for _ in stream:
            pass


async def _call_http(url: str) -> None:
    async with httpx.AsyncClient(timeout=WAIT_SEC) as client:
        (await client.get(url)).raise_for_status()


async def _call_storage(url: str) -> None:
    with pytest.MonkeyPatch.context() as patch:
        config = Config(
            connect_timeout=WAIT_SEC, read_timeout=WAIT_SEC, retries={"total_max_attempts": 1}
        )
        patch.setattr(storage, "S3_CONFIG", config)
        patch.setattr(settings, "S3_ENDPOINT_URL", url)
        await S3StorageProvider().download_bytes("hinh.png")


CALLS = pytest.mark.parametrize("call", [_call_llm, _call_http, _call_storage])


async def _error_of(call: Callable[[str], Awaitable[None]], url: str) -> Exception:
    async with asyncio.timeout(10):
        try:
            await call(url)
        except Exception as error:
            return error
    raise AssertionError("Lệnh gọi phải lỗi")


@CALLS
@pytest.mark.parametrize(
    ("status", "temporary"),
    [(s, True) for s in (429, 502, 503, 504)] + [(s, False) for s in (400, 401, 403, 404, 500)],
)
async def test_status_codes(serve: Serve, call, status: int, temporary: bool):
    url = await serve(f"HTTP/1.1 {status} X\r\nContent-Length: 0\r\n\r\n".encode())
    error = await _error_of(call, url)
    assert is_temporary(error) is temporary, repr(error)


@CALLS
@pytest.mark.parametrize("reply", [None, b"", CUT_OFF], ids=["no-answer", "closed", "cut-off"])
async def test_lost_connection(serve: Serve, call, reply: bytes | None):
    error = await _error_of(call, await serve(reply))
    assert is_temporary(error), repr(error)


@CALLS
async def test_refused_connection(call):
    error = await _error_of(call, "http://127.0.0.1:1")
    assert is_temporary(error), repr(error)


def test_bad_data_and_bugs_are_not_temporary():
    with pytest.raises(ValidationError) as invalid:
        OutlineSection.model_validate({"title": []})
    errors = [
        invalid.value,
        KeyError("prompts"),
        RuntimeError("Runpod job job-1 failed (FAILED)"),
        FileNotFoundError("hinh.png"),
        httpx.UnsupportedProtocol("Request URL is missing a protocol"),
    ]
    assert [error for error in errors if is_temporary(error)] == []


def test_gpu_job_out_of_time_is_temporary():
    assert is_temporary(TimeoutError("Runpod job job-1 timed out after 300s."))
    assert is_temporary(RemoteJobTimedOut("Runpod job job-1 failed (TIMED_OUT)"))
