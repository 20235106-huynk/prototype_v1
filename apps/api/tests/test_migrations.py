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
VECTOR_INDEX = "0007_add_material_sections_hnsw"
PACK_DESIGN = "0008_subject_pack_design_preset"
DELETED_RUNS = "0009_deleted_run_counts"
VISUAL_ELEMENTS = "0012_visual_elements"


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
    # Tài liệu có từ trước phải dùng được ngay, không bị coi là đang đọc.
    assert await db.fetchval("SELECT indexing_status FROM learning_materials") == "ready"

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


async def test_vector_index_can_be_removed_and_added_back(empty_database_url: str):
    user_id, material_id = uuid.uuid4(), uuid.uuid4()

    async def index_definition(db: asyncpg.Connection) -> str | None:
        return await db.fetchval(
            "SELECT indexdef FROM pg_indexes"
            " WHERE indexname = 'ix_material_sections_embedding_hnsw'"
        )

    await _alembic(command.upgrade, VECTOR_INDEX)
    db = await _connect(empty_database_url)
    definition = await index_definition(db)
    assert "USING hnsw (embedding vector_cosine_ops)" in definition
    assert "m='16'" in definition and "ef_construction='64'" in definition
    await db.execute(
        "INSERT INTO users (id, email, hashed_password, created_at, updated_at)"
        " VALUES ($1, 'teacher@example.com', 'not-a-real-hash', now(), now())",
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
        "INSERT INTO material_sections"
        " (id, material_id, section_code, section_index, embedding, created_at)"
        " VALUES ($1, $2, 'sec_01', 1, $3::text::vector, now())",
        uuid.uuid4(),
        material_id,
        str([1.0] * settings.EMBEDDING_DIM),
    )
    await db.close()

    await _alembic(command.downgrade, "-1")
    db = await _connect(empty_database_url)
    assert await index_definition(db) is None
    await db.close()

    await _alembic(command.upgrade, "head")
    await _alembic(command.check)
    db = await _connect(empty_database_url)
    assert await index_definition(db) == definition
    assert await db.fetchval("SELECT count(embedding) FROM material_sections") == 1
    await db.close()


async def test_pack_design_columns_both_ways(empty_database_url: str):
    await _alembic(command.upgrade, VECTOR_INDEX)
    db = await _connect(empty_database_url)
    await db.execute(
        "INSERT INTO subject_packs (id, slug, name, pedagogical_framework, slide_blueprint_rules,"
        " teacher_style_guidelines, created_at, updated_at)"
        " VALUES ($1, 'custom-duoc-ly', 'Dược lý', 'Ca', 'Mở đầu', 'Ngắn gọn', now(), now())",
        uuid.uuid4(),
    )
    await db.close()

    async def pack() -> dict:
        db = await _connect(empty_database_url)
        row = await db.fetchrow("SELECT * FROM subject_packs")
        await db.close()
        return dict(row)

    before = await pack()
    await _alembic(command.upgrade, PACK_DESIGN)
    added = {"preferred_elements": "[]", "visual_style_prompt": "", "background_motif": "none"}
    assert await pack() == before | added

    await _alembic(command.downgrade, "-1")
    assert await pack() == before

    await _alembic(command.upgrade, "head")
    await _alembic(command.check)
    assert await pack() == before | added


async def test_deleted_run_counts_both_ways_with_an_existing_user(empty_database_url: str):
    await _alembic(command.upgrade, PACK_DESIGN)
    db = await _connect(empty_database_url)
    await db.execute(
        "INSERT INTO users (id, email, hashed_password, credit_balance, created_at, updated_at)"
        " VALUES ($1, 'teacher@example.com', 'not-a-real-hash', 90, now(), now())",
        uuid.uuid4(),
    )
    await db.close()

    async def user() -> dict:
        db = await _connect(empty_database_url)
        row = await db.fetchrow("SELECT * FROM users")
        await db.close()
        return dict(row)

    before = await user()
    await _alembic(command.upgrade, DELETED_RUNS)
    added = {"deleted_outline_runs": 0, "deleted_narration_runs": 0, "deleted_runs_date": None}
    assert await user() == before | added

    await _alembic(command.downgrade, "-1")
    assert await user() == before

    await _alembic(command.upgrade, "head")
    await _alembic(command.check)
    # Migration sau này có thể thêm cột khác, nên chỉ so các cột của bước này.
    assert (await user()).items() >= (before | added).items()


async def test_visual_elements_table_both_ways(empty_database_url: str):
    async def state() -> tuple:
        db = await _connect(empty_database_url)
        table = await db.fetchval("SELECT to_regclass('visual_elements')")
        types = await db.fetchval(
            "SELECT count(*) FROM pg_type WHERE typname LIKE 'visual_element%' AND typtype = 'e'"
        )
        indexes = {
            row["indexname"]: row["indexdef"]
            for row in await db.fetch(
                "SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'visual_elements'"
            )
        }
        await db.close()
        return table, types, indexes

    await _alembic(command.upgrade, VISUAL_ELEMENTS)
    created = await state()
    assert created[:2] == ("visual_elements", 2)
    definitions = " ".join(created[2].values())
    assert "USING hnsw (embedding vector_cosine_ops)" in definitions
    assert "btree (subject_pack, status)" in definitions
    assert "(concept_key)" in definitions

    await _alembic(command.downgrade, "-1")
    assert await state() == (None, 0, {})

    await _alembic(command.upgrade, "head")
    await _alembic(command.check)
    assert await state() == created


async def test_database_password_may_contain_percent_sign(
    empty_database_url: str, monkeypatch: pytest.MonkeyPatch
):
    password = make_url(empty_database_url).password
    encoded = "".join(f"%{byte:02X}" for byte in password.encode())
    monkeypatch.setattr(
        settings, "DATABASE_URL", empty_database_url.replace(f":{password}@", f":{encoded}@")
    )
    assert "%" in settings.DATABASE_URL

    await _alembic(command.upgrade, "head")

    db = await _connect(empty_database_url)
    assert await db.fetchval("SELECT to_regclass('users')") == "users"
    await db.close()
