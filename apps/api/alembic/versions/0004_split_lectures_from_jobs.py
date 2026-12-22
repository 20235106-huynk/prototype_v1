"""Tách bảng lectures (nội dung) khỏi lecture_jobs (lần chạy).

Chưa có dữ liệu thật, nên bảng lecture_jobs được xóa và tạo lại, KHÔNG chuyển job cũ sang.
Sổ cái credit_transactions được giữ, chỉ mất liên kết tới job đã xóa.

Revision ID: 0004_split_lectures_from_jobs
Revises: 0003_credit_tx_idempotency_key
Create Date: 2026-12-22 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_split_lectures_from_jobs"
down_revision: str | None = "0003_credit_tx_idempotency_key"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JOB_STATUSES = (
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
)


def _uuid() -> postgresql.UUID:
    return postgresql.UUID(as_uuid=True)


def _jsonb() -> postgresql.JSONB:
    return postgresql.JSONB(astext_type=sa.Text())


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    ]


def _create_enum(name: str, *values: str) -> postgresql.ENUM:
    """Tạo kiểu enum bằng lệnh riêng.

    Không để create_table tự tạo: khi nâng cấp database rỗng, Alembic nhớ rằng kiểu cùng tên
    đã được tạo ở 0001 và bỏ qua, dù ta vừa xóa nó.
    """
    enum_type = postgresql.ENUM(*values, name=name, create_type=False)
    enum_type.create(op.get_bind(), checkfirst=False)
    return enum_type


def _drop_lecture_jobs() -> None:
    """Gỡ liên kết từ sổ cái rồi xóa bảng và các kiểu enum của nó."""
    op.drop_constraint(
        "credit_transactions_lecture_job_id_fkey", "credit_transactions", type_="foreignkey"
    )
    op.execute("UPDATE credit_transactions SET lecture_job_id = NULL")
    op.drop_table("lecture_jobs")
    op.execute("DROP TYPE lecture_job_status")


def _link_ledger_to_lecture_jobs() -> None:
    op.create_foreign_key(
        "credit_transactions_lecture_job_id_fkey",
        "credit_transactions",
        "lecture_jobs",
        ["lecture_job_id"],
        ["id"],
        ondelete="SET NULL",
    )


def upgrade() -> None:
    _drop_lecture_jobs()
    op.execute("DROP TYPE lecture_output_mode")
    job_status = _create_enum("lecture_job_status", *JOB_STATUSES, "cancelled")

    op.add_column(
        "users",
        sa.Column("daily_preview_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("users", sa.Column("preview_quota_date", sa.Date(), nullable=True))

    op.create_table(
        "lectures",
        sa.Column("id", _uuid(), primary_key=True),
        sa.Column(
            "user_id", _uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "material_id",
            _uuid(),
            sa.ForeignKey("learning_materials.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_page_start", sa.Integer(), nullable=True),
        sa.Column("source_page_end", sa.Integer(), nullable=True),
        # Khóa ngoại được thêm ở 0005, khi đã có bảng curriculum_items.
        sa.Column("curriculum_item_id", _uuid(), nullable=True),
        sa.Column(
            "source_lecture_id",
            _uuid(),
            sa.ForeignKey("lectures.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("grade_level", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="45"),
        sa.Column("teaching_goals", sa.Text(), nullable=False, server_default=""),
        sa.Column("objectives", _jsonb(), nullable=False, server_default="[]"),
        sa.Column("subject_pack", sa.String(length=64), nullable=False, server_default="general"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="vi"),
        sa.Column("include_images", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "status",
            sa.Enum("draft", "outline_ready", "slides_ready", name="lecture_status"),
            nullable=False,
            server_default="draft",
        ),
        sa.Column("outline_json", _jsonb(), nullable=True),
        sa.Column("outline_source_hash", sa.String(length=64), nullable=True),
        sa.Column("deck_json", _jsonb(), nullable=True),
        sa.Column("slides_source_hash", sa.String(length=64), nullable=True),
        sa.Column("deck_previous_json", _jsonb(), nullable=True),
        sa.Column("render_options", _jsonb(), nullable=True),
        sa.Column("content_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("share_token", sa.String(length=64), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("share_token", name="lectures_share_token_key"),
    )
    op.create_index("ix_lectures_user_id", "lectures", ["user_id"])
    op.create_index("ix_lectures_material_id", "lectures", ["material_id"])

    op.create_table(
        "lecture_jobs",
        sa.Column("id", _uuid(), primary_key=True),
        sa.Column(
            "lecture_id",
            _uuid(),
            sa.ForeignKey("lectures.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id", _uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "kind",
            sa.Enum(
                "outline",
                "slides",
                "slide_rewrite",
                "image",
                "narration",
                "video",
                name="run_kind",
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            job_status,
            nullable=False,
            server_default="queued",
        ),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("credit_cost", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("target_slide_ids", _jsonb(), nullable=True),
        sa.Column("run_input", _jsonb(), nullable=True),
        sa.Column("deck_snapshot", _jsonb(), nullable=True),
        sa.Column("input_hash", sa.String(length=64), nullable=True),
        sa.Column("voice", sa.String(length=64), nullable=True),
        sa.Column("render_options", _jsonb(), nullable=True),
        sa.Column("agent_trace", _jsonb(), nullable=True),
        sa.Column("video_key", sa.String(length=500), nullable=True),
        sa.Column("video_chapters", _jsonb(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_lecture_jobs_lecture_id", "lecture_jobs", ["lecture_id"])
    op.create_index("ix_lecture_jobs_user_id", "lecture_jobs", ["user_id"])
    op.create_index("ix_lecture_jobs_status", "lecture_jobs", ["status"])
    op.create_index(
        "uq_lecture_jobs_active_run",
        "lecture_jobs",
        ["lecture_id"],
        unique=True,
        postgresql_where=sa.text("status NOT IN ('completed', 'failed', 'cancelled')"),
    )
    _link_ledger_to_lecture_jobs()

    op.add_column(
        "learning_materials",
        sa.Column("pages_read", _jsonb(), nullable=False, server_default="[]"),
    )
    op.add_column("material_sections", sa.Column("page_start", sa.Integer(), nullable=True))
    op.add_column("material_sections", sa.Column("page_end", sa.Integer(), nullable=True))
    op.add_column("subject_packs", sa.Column("standards_json", _jsonb(), nullable=True))


def downgrade() -> None:
    """Trả lại đúng cấu trúc bảng của 0002. Bài giảng và lần chạy bị xóa."""
    op.drop_column("subject_packs", "standards_json")
    op.drop_column("material_sections", "page_end")
    op.drop_column("material_sections", "page_start")
    op.drop_column("learning_materials", "pages_read")

    _drop_lecture_jobs()
    op.execute("DROP TYPE run_kind")
    op.drop_table("lectures")
    op.execute("DROP TYPE lecture_status")
    op.drop_column("users", "preview_quota_date")
    op.drop_column("users", "daily_preview_count")

    output_mode = _create_enum("lecture_output_mode", "slides", "video")
    job_status = _create_enum("lecture_job_status", *JOB_STATUSES)

    op.create_table(
        "lecture_jobs",
        sa.Column("id", _uuid(), primary_key=True),
        sa.Column(
            "user_id", _uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "material_id",
            _uuid(),
            sa.ForeignKey("learning_materials.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("subject_pack", sa.String(length=64), nullable=False, server_default="general"),
        sa.Column(
            "output_mode",
            output_mode,
            nullable=False,
            server_default="video",
        ),
        sa.Column("include_images", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="vi"),
        sa.Column("voice", sa.String(length=64), nullable=False, server_default="vi-female-1"),
        sa.Column(
            "status",
            job_status,
            nullable=False,
            server_default="queued",
        ),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("credit_cost", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("lesson_plan_md", sa.Text(), nullable=True),
        sa.Column("deck_json", _jsonb(), nullable=True),
        sa.Column("render_options", _jsonb(), nullable=True),
        sa.Column("agent_trace", _jsonb(), nullable=True),
        sa.Column("slide_html_key", sa.String(length=500), nullable=True),
        sa.Column("slide_image_keys", _jsonb(), nullable=True),
        sa.Column("video_key", sa.String(length=500), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_lecture_jobs_user_id", "lecture_jobs", ["user_id"])
    op.create_index("ix_lecture_jobs_material_id", "lecture_jobs", ["material_id"])
    op.create_index("ix_lecture_jobs_status", "lecture_jobs", ["status"])
    _link_ledger_to_lecture_jobs()
