"""Fixture dùng chung cho test backend.

Test cần PostgreSQL đã migrate: `docker compose up -d postgres` rồi `make migrate`.
"""

import os
import shutil
import tempfile
import uuid
from collections.abc import AsyncGenerator, Callable
from typing import Any

# Phải đặt trước khi import app: settings chỉ đọc môi trường một lần. Biến môi trường được ưu
# tiên hơn file .env, nên khóa thật trong .env không lọt vào test.
_storage_dir = tempfile.TemporaryDirectory(prefix="lecture-test-")
_private_storage_dir = tempfile.TemporaryDirectory(prefix="lecture-test-private-")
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
        "LOCAL_PRIVATE_STORAGE_DIR": _private_storage_dir.name,
    }
)

import httpx
import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core import rate_limit
from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token, decode_token, hash_password
from app.domains import cleanup
from app.domains.auth.models import User, UserRole
from app.domains.elements.models import VisualElement
from app.domains.materials import isolated
from app.main import app

# CI đặt REQUIRE_FFMPEG để các test âm thanh không bị bỏ qua mà không ai biết.
needs_ffmpeg = pytest.mark.skipif(
    not shutil.which("ffmpeg") and not os.environ.get("REQUIRE_FFMPEG"),
    reason="Máy chưa cài ffmpeg",
)

USER_PASSWORD = "test-only-password"
_password_hash = hash_password(USER_PASSWORD)


def auth_headers(user: User) -> dict[str, str]:
    """Header đăng nhập của một user trong test."""
    token = create_access_token(subject=str(user.id), role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


def signed_key(url: str) -> str:
    """Khóa của file mà URL ký trỏ tới. Hai lần ký một file cho hai URL khác nhau."""
    prefix, _, ticket = url.rpartition("/")
    assert prefix == f"{settings.API_V1_PREFIX}/files"
    return decode_token(ticket)["key"]


@pytest.fixture(autouse=True)
def memory_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mỗi test đếm tần suất trong bộ nhớ từ số 0, không dồn vào khóa Redis của test khác."""

    async def hit(key: str, window_seconds: int) -> tuple[int, int]:
        return rate_limit._hit_memory(key, window_seconds)

    rate_limit._memory.clear()
    monkeypatch.setattr(rate_limit, "_hit", hit)


@pytest.fixture(autouse=True)
def read_files_in_process(monkeypatch: pytest.MonkeyPatch) -> None:
    """Đọc file ngay trong tiến trình test, để monkeypatch các giới hạn có tác dụng.

    Tiến trình con thật được thử ở test_isolated_reading.py.
    """

    def call(_cancelled: Any, function: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        return function(*args, **kwargs)

    monkeypatch.setattr(isolated, "_run_child", call)


@pytest.fixture(autouse=True)
def cleanup_queue(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    """Bước dọn file mở kết nối riêng cho từng test và không đụng Redis. Trả các việc đã hẹn."""
    jobs: list[tuple] = []

    class Queue:
        async def enqueue_job(self, *args: object, **options: object) -> None:
            jobs.append((args, options))

    async def get_pool() -> Queue:
        return Queue()

    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    monkeypatch.setattr(cleanup, "AsyncSessionLocal", sessions)
    monkeypatch.setattr(cleanup, "get_arq_pool", get_pool)
    return jobs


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


async def _add_user(db: AsyncSession, role: UserRole) -> User:
    user = User(
        email=f"{uuid.uuid4()}@example.com",
        hashed_password=_password_hash,
        role=role,
        credit_balance=30,
    )
    db.add(user)
    await db.commit()
    return user


@pytest.fixture
async def normal_user(db_session: AsyncSession) -> User:
    return await _add_user(db_session, UserRole.USER)


@pytest.fixture
async def admin_user(db_session: AsyncSession) -> User:
    return await _add_user(db_session, UserRole.ADMIN)


@pytest.fixture
def user_headers(normal_user: User) -> dict[str, str]:
    return auth_headers(normal_user)


@pytest.fixture
def admin_headers(admin_user: User) -> dict[str, str]:
    return auth_headers(admin_user)


@pytest.fixture
async def real_sessions() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    """Session có kết nối riêng và commit thật, để thử khóa dòng. Test phải tự xóa dữ liệu."""
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    await engine.dispose()


@pytest.fixture
async def committed_user(
    real_sessions: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[User, None]:
    user = User(
        email=f"{uuid.uuid4()}@example.com", hashed_password="not-a-real-hash", credit_balance=30
    )
    async with real_sessions() as session:
        session.add(user)
        await session.commit()
    yield user
    async with real_sessions() as session:
        # Giao dịch credit bị xóa theo nhờ ON DELETE CASCADE. Hình trong kho thì không.
        await session.execute(delete(VisualElement).where(VisualElement.created_by_id == user.id))
        await session.execute(delete(User).where(User.id == user.id))
        await session.commit()
