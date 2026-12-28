import asyncio
import logging

from sqlalchemy import text

from app.core.database import engine
from app.core.redis import get_redis

logger = logging.getLogger(__name__)

# Thời gian chờ tối đa (giây) cho mỗi phép kiểm tra kết nối.
TIMEOUT_SEC = 2.0


async def _check_database() -> bool:
    try:
        async with asyncio.timeout(TIMEOUT_SEC):
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        # Chỉ ghi tên loại lỗi để tránh lọt chuỗi kết nối hay mật khẩu vào log.
        logger.warning("Kiểm tra PostgreSQL thất bại: %s", type(exc).__name__)
        return False


async def _check_redis() -> bool:
    try:
        async with asyncio.timeout(TIMEOUT_SEC):
            await get_redis().ping()
        return True
    except Exception as exc:
        logger.warning("Kiểm tra Redis thất bại: %s", type(exc).__name__)
        return False


async def check_dependencies() -> dict[str, str]:
    """Kiểm tra song song PostgreSQL và Redis trong giới hạn TIMEOUT_SEC."""
    db_ok, redis_ok = await asyncio.gather(_check_database(), _check_redis())
    return {
        "database": "ok" if db_ok else "error",
        "redis": "ok" if redis_ok else "error",
    }
