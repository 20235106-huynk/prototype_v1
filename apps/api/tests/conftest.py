"""Fixture dùng chung cho test backend.

Test cần PostgreSQL đã migrate: `docker compose up -d postgres` rồi `make migrate`.
"""

import os
import tempfile
from collections.abc import AsyncGenerator

# Phải đặt trước khi import app: settings chỉ đọc môi trường một lần. Biến môi trường được ưu
# tiên hơn file .env, nên khóa thật trong .env không lọt vào test.
_storage_dir = tempfile.TemporaryDirectory(prefix="lecture-test-")
os.environ.update(
    {
        "APP_ENV": "test",
        "DEBUG": "false",
        "LLM_MOCK_MODE": "true",
        "IMAGE_GEN_MOCK_MODE": "true",
        "TTS_MOCK_MODE": "true",
        "OCR_MOCK_MODE": "true",
        "EMBEDDING_ENABLED": "false",
        "RUNPOD_API_KEY": "",
        "LLM_API_KEY": "",
        "IMAGE_GEN_API_KEY": "",
        "TTS_API_KEY": "",
        "OCR_API_KEY": "",
        "EMBEDDING_API_KEY": "",
        "STORAGE_BACKEND": "local",
        "LOCAL_STORAGE_DIR": _storage_dir.name,
    }
)

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.database import get_db
from app.main import app

# TODO(PR-TEST-02): Thêm fixture normal_user và admin_user kèm header JWT.


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Session mà commit() chỉ đóng SAVEPOINT; hết test thì mọi thay đổi được rollback.

    Code tự mở AsyncSessionLocal (trang /admin, CLI, worker) không đi qua session này.
    """
    # Mỗi test có event loop riêng nên không dùng lại kết nối của engine trong app.
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
            autoflush=False,
        ) as session:
            yield session
        await transaction.rollback()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[httpx.AsyncClient, None]:
    """Gọi API ngay trong tiến trình, dùng chung db_session với test."""
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as http:
            yield http
    finally:
        app.dependency_overrides.pop(get_db)
