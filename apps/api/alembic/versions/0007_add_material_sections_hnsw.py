"""Thêm chỉ mục còn thiếu và bộ đếm lượt tách bảng chương trình (PR-CORE-01).

Revision ID: 0007_add_material_sections_hnsw
Revises: 0006_material_images
Create Date: 2026-12-23 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_add_material_sections_hnsw"
down_revision: str | None = "0006_material_images"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_material_sections_embedding_hnsw",
        "material_sections",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_with={"m": 16, "ef_construction": 64},
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index("ix_lectures_curriculum_item_id", "lectures", ["curriculum_item_id"])
    op.create_index("ix_lectures_source_lecture_id", "lectures", ["source_lecture_id"])
    op.create_index(
        "ix_credit_transactions_lecture_job_id", "credit_transactions", ["lecture_job_id"]
    )
    op.create_index(
        "ix_lecture_jobs_user_kind_created", "lecture_jobs", ["user_id", "kind", "created_at"]
    )

    op.add_column(
        "users",
        sa.Column("daily_extraction_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("users", sa.Column("extraction_quota_date", sa.Date(), nullable=True))
    op.add_column(
        "curricula",
        sa.Column("extraction_started_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("curricula", "extraction_started_at")
    op.drop_column("users", "extraction_quota_date")
    op.drop_column("users", "daily_extraction_count")

    op.drop_index("ix_lecture_jobs_user_kind_created", table_name="lecture_jobs")
    op.drop_index("ix_credit_transactions_lecture_job_id", table_name="credit_transactions")
    op.drop_index("ix_lectures_source_lecture_id", table_name="lectures")
    op.drop_index("ix_lectures_curriculum_item_id", table_name="lectures")
    op.drop_index("ix_material_sections_embedding_hnsw", table_name="material_sections")
