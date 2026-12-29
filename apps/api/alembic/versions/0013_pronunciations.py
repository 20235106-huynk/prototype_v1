"""Thêm bảng pronunciations cho danh sách cách đọc riêng của giáo viên (PR-PIPE-16).

Revision ID: 0013_pronunciations
Revises: 0012_visual_elements
Create Date: 2026-12-29 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013_pronunciations"
down_revision: str | None = "0012_visual_elements"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "pronunciations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("term", sa.String(length=120), nullable=False),
        sa.Column("term_key", sa.String(length=120), nullable=False),
        sa.Column("reading", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "term_key", name="uq_pronunciations_user_term_key"),
    )
    op.create_index("ix_pronunciations_user_id", "pronunciations", ["user_id"])


def downgrade() -> None:
    op.drop_table("pronunciations")
