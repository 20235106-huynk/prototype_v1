"""Test GET /health."""

import asyncio
from collections.abc import AsyncGenerator
from types import SimpleNamespace

import httpx
import pytest
import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core import health
from app.core.config import settings

# Cổng 1 không có dịch vụ nào nên kết nối bị từ chối ngay.
DEAD_DATABASE = "postgresql+asyncpg://nguoi-dung:mat-khau@127.0.0.1:1/khong-co"
DEAD_REDIS = "redis://127.0.0.1:1/0"


@pytest.fixture(autouse=True)
async def connections(monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[None, None]:
    """Mỗi test có event loop riêng nên không dùng lại kết nối chung của app."""
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    client = aioredis.from_url(settings.REDIS_URL)
    monkeypatch.setattr(health, "engine", engine)
    monkeypatch.setattr(health, "get_redis", lambda: client)
    yield
    await client.aclose()
    await engine.dispose()


async def _health(client: httpx.AsyncClient) -> tuple[int, dict]:
    response = await client.get("/health")
    return response.status_code, response.json()


async def test_health_returns_ok(client: httpx.AsyncClient):
    assert await _health(client) == (
        200,
        {"status": "ok", "service": settings.APP_NAME, "database": "ok", "redis": "ok"},
    )


async def test_dead_database_is_reported_without_details(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    monkeypatch.setattr(health, "engine", create_async_engine(DEAD_DATABASE, poolclass=NullPool))

    # So nguyên câu trả lời: địa chỉ hay tài khoản database không được lọt ra ngoài.
    assert await _health(client) == (
        503,
        {"status": "error", "service": settings.APP_NAME, "database": "error", "redis": "ok"},
    )
    assert "mat-khau" not in caplog.text
    assert [record.levelname for record in caplog.records if record.name == health.__name__]


async def test_dead_redis_is_reported(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch):
    dead = aioredis.from_url(DEAD_REDIS)
    monkeypatch.setattr(health, "get_redis", lambda: dead)

    status, body = await _health(client)

    assert (status, body["status"]) == (503, "error")
    assert (body["database"], body["redis"]) == ("ok", "error")


async def test_hanging_service_does_not_hang_the_check(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    async def ping() -> None:
        await asyncio.sleep(60)

    monkeypatch.setattr(health, "get_redis", lambda: SimpleNamespace(ping=ping))
    monkeypatch.setattr(health, "TIMEOUT_SEC", 0.2)

    async with asyncio.timeout(5):
        status, body = await _health(client)

    assert (status, body["database"], body["redis"]) == (503, "ok", "error")
