"""Thêm bộ đếm lượt miễn phí của các bài đã xóa trong ngày (PR-PIPE-09).

Revision ID: 0008_deleted_run_counts
Revises: 0007_add_material_sections_hnsw
Create Date: 2026-12-25 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_deleted_run_counts"
down_revision: str | None = "0007_add_material_sections_hnsw"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for name in ("deleted_outline_runs", "deleted_narration_runs"):
        op.add_column(
            "users", sa.Column(name, sa.Integer(), nullable=False, server_default="0")
        )
    op.add_column("users", sa.Column("deleted_runs_date", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "deleted_runs_date")
    op.drop_column("users", "deleted_narration_runs")
    op.drop_column("users", "deleted_outline_runs")
