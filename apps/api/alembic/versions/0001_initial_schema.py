"""Initial schema: users, learning_materials, lecture_jobs, credit_transactions.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-20 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            sa.Enum("user", "admin", name="user_role"),
            nullable=False,
            server_default="user",
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("credit_balance", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "learning_materials",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("char_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("page_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("ocr_used", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("sections_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_learning_materials_user_id", "learning_materials", ["user_id"])

    op.create_table(
        "material_sections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "material_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("learning_materials.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("section_code", sa.String(length=32), nullable=False),
        sa.Column("section_index", sa.Integer(), nullable=False),
        sa.Column("heading", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("page_label", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("key_concepts", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("char_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("embedding", Vector(1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_material_sections_material_id", "material_sections", ["material_id"])
    op.create_index("ix_material_sections_section_code", "material_sections", ["section_code"])

    op.create_table(
        "lecture_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "material_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("learning_materials.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("subject_pack", sa.String(length=64), nullable=False, server_default="general"),
        sa.Column(
            "output_mode",
            sa.Enum("slides", "video", name="lecture_output_mode"),
            nullable=False,
            server_default="video",
        ),
        sa.Column("include_images", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="vi"),
        sa.Column("voice", sa.String(length=64), nullable=False, server_default="vi-female-1"),
        sa.Column(
            "status",
            sa.Enum(
                "queued",
                "analyzing",
                "planning",
                "generating_deck",
                "generating_images",
                "rendering_slides",
                "synthesizing_audio",
                "assembling_video",
                "completed",
                "failed",
                name="lecture_job_status",
            ),
            nullable=False,
            server_default="queued",
        ),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("credit_cost", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("lesson_plan_md", sa.Text(), nullable=True),
        sa.Column("deck_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("render_options", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("agent_trace", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("slide_html_key", sa.String(length=500), nullable=True),
        sa.Column("slide_image_keys", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("video_key", sa.String(length=500), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_lecture_jobs_user_id", "lecture_jobs", ["user_id"])
    op.create_index("ix_lecture_jobs_material_id", "lecture_jobs", ["material_id"])
    op.create_index("ix_lecture_jobs_status", "lecture_jobs", ["status"])

    op.create_table(
        "credit_transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "lecture_job_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("lecture_jobs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("balance_after", sa.Integer(), nullable=False),
        sa.Column(
            "tx_type",
            sa.Enum(
                "admin_grant",
                "admin_deduct",
                "job_charge",
                "job_refund",
                name="credit_tx_type",
            ),
            nullable=False,
        ),
        sa.Column("description", sa.String(length=500), nullable=False, server_default=""),
        sa.Column(
            "created_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_credit_transactions_user_id", "credit_transactions", ["user_id"])


def downgrade() -> None:
    op.drop_table("credit_transactions")
    op.drop_table("lecture_jobs")
    op.drop_table("material_sections")
    op.drop_table("learning_materials")
    op.drop_table("users")
    op.execute("DROP TYPE IF EXISTS credit_tx_type")
    op.execute("DROP TYPE IF EXISTS lecture_job_status")
    op.execute("DROP TYPE IF EXISTS lecture_output_mode")
    op.execute("DROP TYPE IF EXISTS user_role")
