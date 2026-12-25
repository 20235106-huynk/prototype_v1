"""Giới hạn tần suất gọi API để chống spam và dò mật khẩu.

Đếm theo cửa sổ cố định trên Redis. Redis lỗi thì đếm tạm trong bộ nhớ của tiến trình, để giáo
viên vẫn đăng nhập và làm việc được; lúc đó mỗi tiến trình uvicorn đếm riêng.
"""

import asyncio
import logging
import math
import time
from collections.abc import Awaitable, Callable

import jwt
from fastapi import HTTPException, Request, status
from fastapi.security.utils import get_authorization_scheme_param
from redis.exceptions import RedisError

from app.core.redis import get_redis
from app.core.security import decode_token

# Redis treo thì không bắt người dùng chờ theo.
REDIS_TIMEOUT_SEC = 1.0

logger = logging.getLogger(__name__)

# Khóa đếm -> (số lần gọi, thời điểm hết cửa sổ). Chỉ dùng khi không gọi được Redis.
_memory: dict[str, tuple[int, float]] = {}


def rate_limit(
    scope: str, max_requests: int, window_seconds: int, *, by_ip: bool = False
) -> Callable[[Request], Awaitable[None]]:
    """Tạo dependency cho FastAPI: quá `max_requests` trong `window_seconds` giây thì chặn.

    Đã đăng nhập thì đếm theo user (nhiều giáo viên chung một Wi-Fi), chưa thì theo IP.
    `by_ip=True` luôn đếm theo IP, dùng cho đăng nhập.
    """

    async def check(request: Request) -> None:
        user_id = None if by_ip else _user_id(request)
        # IP thật do uvicorn lấy từ X-Forwarded-For của Caddy (--forwarded-allow-ips).
        ip = request.client.host if request.client else "unknown"
        caller = f"user:{user_id}" if user_id else f"ip:{ip}"
        count, seconds_left = await _hit(f"rate:{scope}:{caller}", window_seconds)
        if count > max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Bạn thao tác quá nhanh. Hãy thử lại sau {seconds_left} giây.",
                headers={"Retry-After": str(seconds_left)},
            )

    return check


# Dùng chung cho các lần chạy AI trên bài giảng, nghe thử đoạn phải đọc mới và tách bảng chương trình.
# AI gợi ý gói môn có hạn mức riêng (routes_packs.py); tải và đọc tài liệu (có OCR) hiện chưa giới hạn.
limit_ai_run = rate_limit("ai-run", max_requests=10, window_seconds=60)


def _user_id(request: Request) -> str | None:
    """User trong access token. Token thiếu hoặc sai thì None; việc chặn là của route."""
    scheme, token = get_authorization_scheme_param(request.headers.get("Authorization"))
    if scheme.lower() != "bearer":
        return None
    try:
        payload = decode_token(token)
    except jwt.InvalidTokenError:
        return None
    return payload.get("sub") if payload.get("type") == "access" else None


async def _hit(key: str, window_seconds: int) -> tuple[int, int]:
    """Tính thêm một lần gọi. Trả (số lần trong cửa sổ, số giây còn lại của cửa sổ)."""
    try:
        async with asyncio.timeout(REDIS_TIMEOUT_SEC):
            return await _hit_redis(key, window_seconds)
    except (RedisError, OSError, TimeoutError):
        logger.warning("Redis unavailable, rate limiting in memory", exc_info=True)
        return _hit_memory(key, window_seconds)


async def _hit_redis(key: str, window_seconds: int) -> tuple[int, int]:
    # MULTI/EXEC: tiến trình chết giữa chừng cũng không để lại khóa không có hạn.
    # EXPIRE NX (Redis 7) chỉ đặt hạn ở lần đầu, nên gọi dồn không kéo dài cửa sổ.
    async with get_redis().pipeline(transaction=True) as pipeline:
        pipeline.incr(key)
        pipeline.expire(key, window_seconds, nx=True)
        pipeline.ttl(key)
        count, _, seconds_left = await pipeline.execute()
    # TTL làm tròn nên có thể là 0 ngay trước khi hết hạn.
    return count, max(seconds_left, 1)


def _hit_memory(key: str, window_seconds: int) -> tuple[int, int]:
    now = time.monotonic()
    for old_key in [name for name, (_, ends_at) in _memory.items() if ends_at <= now]:
        del _memory[old_key]
    count, ends_at = _memory.get(key, (0, now + window_seconds))
    _memory[key] = (count + 1, ends_at)
    return count + 1, math.ceil(ends_at - now)
