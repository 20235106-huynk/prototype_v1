import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import anyio
import redis.asyncio as aioredis
from arq import create_pool
from arq.connections import ArqRedis, RedisSettings
from redis.asyncio.client import PubSub

from app.core.config import settings

PING_SEC = 15.0
SUBSCRIBE_TIMEOUT_SEC = 5.0

_redis_client: aioredis.Redis | None = None
_arq_pool: ArqRedis | None = None


def get_redis() -> aioredis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client


async def get_arq_pool() -> ArqRedis:
    global _arq_pool
    if _arq_pool is None:
        _arq_pool = await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))
    return _arq_pool


async def close_redis() -> None:
    global _redis_client, _arq_pool
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
    if _arq_pool is not None:
        await _arq_pool.aclose()
        _arq_pool = None


def lecture_channel(lecture_id: str) -> str:
    return f"lecture:events:{lecture_id}"


async def publish_lecture_event(lecture_id: str, event_type: str, data: dict[str, Any]) -> None:
    client = get_redis()
    payload = json.dumps({"event": event_type, "data": data}, ensure_ascii=False)
    await client.publish(lecture_channel(lecture_id), payload)


@asynccontextmanager
async def lecture_subscription(
    lecture_id: str,
) -> AsyncIterator[AsyncIterator[dict[str, Any] | None]]:
    """Đăng ký kênh của một bài rồi mới trả iterator sự kiện.

    Nhờ vậy bên gọi đọc DB sau khi đăng ký và không lọt sự kiện nào ở giữa.
    """
    pubsub = get_redis().pubsub()
    try:
        await pubsub.subscribe(lecture_channel(lecture_id))
        # Chờ Redis xác nhận, vì subscribe() mới chỉ gửi lệnh đi.
        await pubsub.get_message(timeout=SUBSCRIBE_TIMEOUT_SEC)
        yield _listen(pubsub)
    finally:
        # Trình duyệt ngắt thì task bị hủy; che việc hủy để vẫn đóng được kết nối.
        with anyio.CancelScope(shield=True):
            await pubsub.aclose()


async def _listen(pubsub: PubSub) -> AsyncIterator[dict[str, Any] | None]:
    """Phát sự kiện tới khi lần chạy kết thúc; im lặng PING_SEC giây thì phát None."""
    while True:
        message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=PING_SEC)
        if message is None:
            yield None
            continue
        try:
            event = json.loads(message["data"])
        except json.JSONDecodeError:
            continue
        yield event
        if event.get("event") in {"completed", "failed", "cancelled"}:
            return
