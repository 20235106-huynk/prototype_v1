import uuid
from datetime import UTC, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class LearningMaterial(Base):
    __tablename__ = "learning_materials"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # TODO(PR-FLOW-10): Thêm cột pages_read (các khoảng trang đã đọc).
    # Cột được tạo trong migration 0004_split_lectures_from_jobs.py.
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ocr_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sections_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    # TODO(PR-PIPE-02): Thêm indexing_status (ready | processing | failed, server_default="ready")
    # và indexing_error. Migration 0009_material_indexing_status.py.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    user = relationship("User", back_populates="materials")
    lecture_jobs = relationship("LectureJob", back_populates="material")
    sections = relationship(
        "MaterialSection",
        back_populates="material",
        cascade="all, delete-orphan",
        order_by="MaterialSection.section_index",
    )

    def __str__(self) -> str:
        return self.filename


class MaterialSection(Base):
    __tablename__ = "material_sections"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("learning_materials.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    section_code: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    section_index: Mapped[int] = mapped_column(Integer, nullable=False)
    heading: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    # TODO(PR-FLOW-10): Thêm page_start, page_end để lọc và sắp mục theo trang.
    # Cột được tạo trong migration 0004_split_lectures_from_jobs.py.
    page_label: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    key_concepts: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # TODO(PR-CORE-01): Khai báo chỉ mục HNSW (vector_cosine_ops, m=16, ef_construction=64)
    # cho cột này. Migration 0007_add_material_sections_hnsw.py, có cả upgrade và downgrade.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    material = relationship("LearningMaterial", back_populates="sections")

    def __str__(self) -> str:
        return f"{self.section_code}: {self.heading[:40]}"


# TODO(PR-PIPE-10): Thêm bảng material_images (material_id, section_code, page_label,
# storage_key, width, height). Migration 0006_material_images.py.
