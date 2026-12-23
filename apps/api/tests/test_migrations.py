"""Migration chạy được cả hai chiều trên database có dữ liệu."""

import asyncio
import uuid
from collections.abc import AsyncGenerator, Callable
from pathlib import Path

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import make_url

from app.core.config import settings

API_DIR = Path(__file__).resolve().parents[1]
BEFORE_SPLIT = "0003_credit_tx_idempotency_key"


async def _alembic(run: Callable[..., None], *args: str) -> None:
    """Chạy một lệnh Alembic trên settings.DATABASE_URL.

    Cần luồng riêng vì alembic/env.py tự mở event loop. Không đưa alembic.ini vào Config, vì
    env.py sẽ theo đó mà đổi cấu hình logging của các test khác.
    """
    config = Config()
    config.set_main_option("script_location", str(API_DIR / "alembic"))
    await asyncio.to_thread(run, config, *args)


@pytest.fixture
async def empty_database_url(monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[str, None]:
    """Database tạm, để migration không đụng dữ liệu của người đang phát triển."""
    url = make_url(settings.DATABASE_URL)
    name = f"migration_test_{uuid.uuid4().hex}"
    server = await asyncpg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False)
    )
    await server.execute(f"CREATE DATABASE {name}")
    temporary_url = url.set(database=name).render_as_string(hide_password=False)
    monkeypatch.setattr(settings, "DATABASE_URL", temporary_url)
    try:
        yield temporary_url
    finally:
        await server.execute(f"DROP DATABASE {name} WITH (FORCE)")
        await server.close()


async def _connect(database_url: str) -> asyncpg.Connection:
    url = make_url(database_url).set(drivername="postgresql")
    return await asyncpg.connect(url.render_as_string(hide_password=False))


async def _ledger(db: asyncpg.Connection) -> list[tuple]:
    rows = await db.fetch("SELECT amount, balance_after, lecture_job_id FROM credit_transactions")
    return [tuple(row) for row in rows]


async def test_split_lectures_keeps_credit_ledger_both_ways(empty_database_url: str):
    user_id, material_id, job_id, lecture_id = (uuid.uuid4() for _ in range(4))

    await _alembic(command.upgrade, BEFORE_SPLIT)
    db = await _connect(empty_database_url)
    await db.execute(
        "INSERT INTO users (id, email, hashed_password, credit_balance, created_at, updated_at)"
        " VALUES ($1, 'teacher@example.com', 'not-a-real-hash', 90, now(), now())",
        user_id,
    )
    await db.execute(
        "INSERT INTO learning_materials"
        " (id, user_id, filename, content_type, file_size, storage_key, created_at)"
        " VALUES ($1, $2, 'bai.pdf', 'application/pdf', 1, 'bai.pdf', now())",
        material_id,
        user_id,
    )
    await db.execute(
        "INSERT INTO lecture_jobs (id, user_id, material_id, title, created_at, updated_at)"
        " VALUES ($1, $2, $3, 'Quang hợp', now(), now())",
        job_id,
        user_id,
        material_id,
    )
    await db.execute(
        "INSERT INTO credit_transactions"
        " (id, user_id, lecture_job_id, amount, balance_after, tx_type, description, created_at)"
        " VALUES ($1, $2, $3, -10, 90, 'job_charge', 'Slides', now())",
        uuid.uuid4(),
        user_id,
        job_id,
    )
    await db.close()

    await _alembic(command.upgrade, "head")
    db = await _connect(empty_database_url)
    assert await _ledger(db) == [(-10, 90, None)]
    assert await db.fetchval("SELECT count(*) FROM lecture_jobs") == 0
    assert await db.fetchval("SELECT count(*) FROM learning_materials") == 1

    await db.execute(
        "INSERT INTO lectures (id, user_id, material_id, title, created_at, updated_at)"
        " VALUES ($1, $2, $3, 'Quang hợp', now(), now())",
        lecture_id,
        user_id,
        material_id,
    )
    await db.execute(
        "INSERT INTO lecture_jobs (id, lecture_id, user_id, kind, created_at, updated_at)"
        " VALUES ($1, $2, $3, 'slides', now(), now())",
        job_id,
        lecture_id,
        user_id,
    )
    await db.execute("UPDATE credit_transactions SET lecture_job_id = $1", job_id)
    await db.close()

    await _alembic(command.downgrade, BEFORE_SPLIT)
    db = await _connect(empty_database_url)
    assert await _ledger(db) == [(-10, 90, None)]
    assert await db.fetchval("SELECT to_regclass('lectures')") is None
    await db.close()

    await _alembic(command.upgrade, "head")
    # Báo lỗi nếu model có thay đổi mà chưa viết migration.
    await _alembic(command.check)
    db = await _connect(empty_database_url)
    assert await _ledger(db) == [(-10, 90, None)]
    await db.close()
