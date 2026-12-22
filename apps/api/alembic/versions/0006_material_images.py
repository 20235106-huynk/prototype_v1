"""Thêm bảng material_images: hình gốc lấy từ tài liệu (PR-PIPE-10).

Revision ID: 0006_material_images
Revises: 0005_curricula
Create Date: 2026-12-22 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_material_images"
down_revision: str | None = "0005_curricula"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "material_images",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "material_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("learning_materials.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("section_code", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("page_label", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_material_images_material_id", "material_images", ["material_id"])


def downgrade() -> None:
    op.drop_table("material_images")
