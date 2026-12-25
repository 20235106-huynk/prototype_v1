import enum
import uuid
from datetime import UTC, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.core.database import Base


class IndexingStatus(str, enum.Enum):
    READY = "ready"
    PROCESSING = "processing"  # worker đang đọc, bài giảng chưa dùng được
    FAILED = "failed"  # lần đọc gần nhất lỗi; các trang đọc được trước đó vẫn dùng được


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
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Các khoảng trang đã đọc, dạng [{"page_start": 84, "page_end": 88}].
    pages_read: Mapped[list[dict[str, int]]] = mapped_column(JSONB, nullable=False, default=list)
    ocr_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sections_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    indexing_status: Mapped[IndexingStatus] = mapped_column(
        Enum(
            IndexingStatus,
            name="material_indexing_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=IndexingStatus.READY,
        server_default="ready",
    )
    indexing_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Mã của lần đọc nền gần nhất. Job của lần cũ thấy mã đã khác thì tự dừng.
    indexing_run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    # Việc của lần đọc nền: {"page_start": 1, "page_end": 20, "ocr_pages": [2, 3, 7]}.
    indexing_request: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Trống là worker chưa nhận việc.
    indexing_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    indexing_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Trang đã OCR nhưng cả lần đọc chưa xong ({"Page 3": "chữ"}), để đọc lại không tốn tiền nữa.
    ocr_draft: Mapped[dict[str, str]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    user = relationship("User", back_populates="materials")
    lectures = relationship("Lecture", back_populates="material")
    images = relationship("MaterialImage", back_populates="material", cascade="all, delete-orphan")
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
    __table_args__ = (
        # Hiện chưa truy vấn nào dùng chỉ mục này: fetch_grounded_context (indexer.py) lọc theo tài
        # liệu trước rồi so vector chính xác. Chỉ có ích khi tìm trên cả kho tài liệu.
        Index(
            "ix_material_sections_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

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
    page_label: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    # Số trang đầu và cuối của mục, để lọc và sắp theo trang. File không có trang thì để trống.
    page_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    key_concepts: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(settings.EMBEDDING_DIM), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    material = relationship("LearningMaterial", back_populates="sections")

    def __str__(self) -> str:
        return f"{self.section_code}: {self.heading[:40]}"


class MaterialImage(Base):
    """Hình gốc lấy ra từ tài liệu, ưu tiên đưa lên slide trước hình AI."""

    __tablename__ = "material_images"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("learning_materials.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    section_code: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    page_label: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    material = relationship("LearningMaterial", back_populates="images")
