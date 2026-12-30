"""Thêm loại tiết, chia thời gian, sức học và tùy chọn của gói môn vào lectures.

Revision ID: 0014_lecture_pack_options
Revises: 0013_pronunciations
Create Date: 2026-12-30 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0014_lecture_pack_options"
down_revision: str | None = "0013_pronunciations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("lectures", sa.Column("pack_version", sa.Integer(), nullable=True))
    op.add_column(
        "lectures",
        sa.Column("lesson_type_id", sa.String(length=64), nullable=False, server_default=""),
    )
    op.add_column(
        "lectures",
        sa.Column("activity_minutes", postgresql.JSONB(), nullable=False, server_default="{}"),
    )
    op.add_column(
        "lectures",
        sa.Column(
            "ability_level", sa.String(length=16), nullable=False, server_default="standard"
        ),
    )
    op.add_column(
        "lectures",
        sa.Column("pack_options", postgresql.JSONB(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    for column in (
        "pack_options",
        "ability_level",
        "activity_minutes",
        "lesson_type_id",
        "pack_version",
    ):
        op.drop_column("lectures", column)
