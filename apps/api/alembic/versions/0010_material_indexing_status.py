"""Thêm trạng thái đọc nền cho tài liệu (PR-PIPE-02).

Revision ID: 0010_material_indexing_status
Revises: 0007_add_material_sections_hnsw
Create Date: 2026-12-25 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010_material_indexing_status"
down_revision: str | None = "0007_add_material_sections_hnsw"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUS = postgresql.ENUM(
    "ready", "processing", "failed", name="material_indexing_status", create_type=False
)


def upgrade() -> None:
    STATUS.create(op.get_bind(), checkfirst=True)
    # Tài liệu cũ đã đọc xong từ lúc tải lên, nên mặc định là ready.
    op.add_column(
        "learning_materials",
        sa.Column("indexing_status", STATUS, nullable=False, server_default="ready"),
    )
    for column in (
        sa.Column("indexing_error", sa.Text(), nullable=True),
        sa.Column("indexing_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("indexing_request", postgresql.JSONB(), nullable=True),
        sa.Column("indexing_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("indexing_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ocr_draft", postgresql.JSONB(), nullable=False, server_default="{}"),
    ):
        op.add_column("learning_materials", column)


def downgrade() -> None:
    for name in (
        "ocr_draft",
        "indexing_updated_at",
        "indexing_started_at",
        "indexing_request",
        "indexing_run_id",
        "indexing_error",
        "indexing_status",
    ):
        op.drop_column("learning_materials", name)
    STATUS.drop(op.get_bind(), checkfirst=True)
