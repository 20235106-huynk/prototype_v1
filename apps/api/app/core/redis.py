import json
from collections.abc import AsyncGenerator
from typing import Any

import redis.asyncio as aioredis
from arq import create_pool
from arq.connections import ArqRedis, RedisSettings

from app.core.config import settings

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


def lecture_channel(job_id: str) -> str:
    return f"lecture:events:{job_id}"


async def publish_lecture_event(job_id: str, event_type: str, data: dict[str, Any]) -> None:
    client = get_redis()
    payload = json.dumps({"event": event_type, "data": data}, ensure_ascii=False)
    await client.publish(lecture_channel(job_id), payload)


async def subscribe_lecture_events(job_id: str) -> AsyncGenerator[dict[str, Any], None]:
    client = get_redis()
    pubsub = client.pubsub()
    channel = lecture_channel(job_id)
    await pubsub.subscribe(channel)
    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            raw = message["data"]
            try:
                parsed = json.loads(raw)
                yield parsed
                # TODO(PR-FLOW-11): Thêm "cancelled", nếu không luồng SSE sẽ treo khi giáo viên bấm Dừng.
                if parsed.get("event") in {"completed", "failed"}:
                    break
            except json.JSONDecodeError:
                continue
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()
