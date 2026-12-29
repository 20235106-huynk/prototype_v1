"""Thêm bảng visual_elements cho kho hình tái sử dụng (PR-LIB-02).

Revision ID: 0012_visual_elements
Revises: 0011_user_session_version
Create Date: 2026-12-29 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from app.core.config import settings

revision: str = "0012_visual_elements"
down_revision: str | None = "0011_user_session_version"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "visual_elements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("subject_pack", sa.String(length=64), nullable=False),
        sa.Column(
            "kind",
            sa.Enum("sticker", "character", "scene", "motif", name="visual_element_kind"),
            nullable=False,
        ),
        sa.Column("concept_key", sa.String(length=160), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column(
            "tags",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("prompt_used", sa.Text(), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("has_alpha", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("embedding", Vector(settings.EMBEDDING_DIM), nullable=True),
        sa.Column("usage_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "status",
            sa.Enum("auto", "verified", "hidden", name="visual_element_status"),
            nullable=False,
            server_default="auto",
        ),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_visual_elements_concept_key", "visual_elements", ["concept_key"])
    op.create_index(
        "ix_visual_elements_subject_pack_status",
        "visual_elements",
        ["subject_pack", "status"],
    )
    op.create_index(
        "ix_visual_elements_embedding_hnsw",
        "visual_elements",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_with={"m": 16, "ef_construction": 64},
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    op.drop_table("visual_elements")
    op.execute("DROP TYPE visual_element_status")
    op.execute("DROP TYPE visual_element_kind")
