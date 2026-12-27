"""Thêm cột session_version cho bảng users (PR-CORE-07).

Revision ID: 0011_user_session_version
Revises: 0010_material_indexing_status
Create Date: 2026-12-28 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_user_session_version"
down_revision: str | None = "0010_material_indexing_status"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("users", "session_version")
