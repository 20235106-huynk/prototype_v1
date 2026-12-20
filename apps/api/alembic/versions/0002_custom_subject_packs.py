"""Add subject_packs table for user-created AI-assisted subject packs.

Revision ID: 0002_custom_subject_packs
Revises: 0001_initial_schema
Create Date: 2026-12-20 23:25:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_custom_subject_packs"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "subject_packs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("pedagogical_framework", sa.String(length=180), nullable=False),
        sa.Column(
            "competency_standards",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("slide_blueprint_rules", sa.Text(), nullable=False),
        sa.Column("teacher_style_guidelines", sa.Text(), nullable=False),
        sa.Column(
            "preferred_layouts",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "critic_rubric",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "default_theme_name",
            sa.String(length=32),
            nullable=False,
            server_default="academic_dark",
        ),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_subject_packs_user_id", "subject_packs", ["user_id"])
    op.create_index("ix_subject_packs_slug", "subject_packs", ["slug"], unique=True)


def downgrade() -> None:
    op.drop_table("subject_packs")
