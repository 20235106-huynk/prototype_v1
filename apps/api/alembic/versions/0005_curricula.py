"""Thêm bảng curricula và curriculum_items (PR-FLOW-12).

Revision ID: 0005_curricula
Revises: 0004_split_lectures_from_jobs
Create Date: 2026-12-22 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_curricula"
down_revision: str | None = "0004_split_lectures_from_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "curricula",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("subject_name", sa.String(length=140), nullable=False, server_default=""),
        sa.Column("grade_level", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("storage_key", sa.String(length=500), nullable=True),
        sa.Column(
            "status",
            sa.Enum("extracting", "draft", "ready", "failed", name="curriculum_status"),
            nullable=False,
            server_default="draft",
        ),
        sa.Column("lesson_structure", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_curricula_user_id", "curricula", ["user_id"])

    op.create_table(
        "curriculum_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "curriculum_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("curricula.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("item_index", sa.Integer(), nullable=False),
        sa.Column("topic", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("lesson_title", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("periods", sa.Integer(), nullable=True),
        sa.Column(
            "objectives",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("page_label", sa.String(length=64), nullable=True),
    )
    op.create_index("ix_curriculum_items_curriculum_id", "curriculum_items", ["curriculum_id"])

    op.create_foreign_key(
        "lectures_curriculum_item_id_fkey",
        "lectures",
        "curriculum_items",
        ["curriculum_item_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("lectures_curriculum_item_id_fkey", "lectures", type_="foreignkey")
    op.drop_table("curriculum_items")
    op.drop_table("curricula")
    op.execute("DROP TYPE curriculum_status")
