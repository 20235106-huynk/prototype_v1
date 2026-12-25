"""Thêm ba trường thiết kế của gói môn: khối ưu tiên, phong cách vẽ, họa tiết nền (PR-DS-02).

Revision ID: 0008_subject_pack_design_preset
Revises: 0007_add_material_sections_hnsw
Create Date: 2026-12-25 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_subject_pack_design_preset"
down_revision: str | None = "0007_add_material_sections_hnsw"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "subject_packs",
        sa.Column(
            "preferred_elements",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
    )
    op.add_column(
        "subject_packs",
        sa.Column("visual_style_prompt", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "subject_packs",
        sa.Column("background_motif", sa.String(length=32), nullable=False, server_default="none"),
    )


def downgrade() -> None:
    op.drop_column("subject_packs", "background_motif")
    op.drop_column("subject_packs", "visual_style_prompt")
    op.drop_column("subject_packs", "preferred_elements")
