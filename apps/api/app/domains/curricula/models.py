import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class CurriculumStatus(str, enum.Enum):
    EXTRACTING = "extracting"  # AI đang tách bảng
    DRAFT = "draft"  # chờ giáo viên duyệt
    READY = "ready"  # đã duyệt, dùng để tạo bài được
    FAILED = "failed"


class Curriculum(TimestampMixin, Base):
    """Chương trình dạy do người dùng nạp. Riêng tư, trừ khi Admin mở công khai."""

    __tablename__ = "curricula"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(140), nullable=False, default="")
    grade_level: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    # File gốc, nếu chương trình được tạo từ file.
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[CurriculumStatus] = mapped_column(
        Enum(
            CurriculumStatus,
            name="curriculum_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=CurriculumStatus.DRAFT,
    )
    # Lúc worker nhận việc tách bảng. Trống là còn trong hàng đợi, xóa lúc này thì được hoàn phí.
    extraction_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Khung tiết dạy (danh sách LessonActivity), nếu chương trình có quy định.
    lesson_structure: Mapped[list[dict] | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    items = relationship(
        "CurriculumItem",
        back_populates="curriculum",
        cascade="all, delete-orphan",
        order_by="CurriculumItem.item_index",
    )

    def __str__(self) -> str:
        return self.name


class CurriculumItem(Base):
    """Một bài trong chương trình. Ô không có trong file thì để trống."""

    __tablename__ = "curriculum_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    curriculum_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("curricula.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    item_index: Mapped[int] = mapped_column(Integer, nullable=False)
    topic: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    lesson_title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    periods: Mapped[int | None] = mapped_column(Integer, nullable=True)  # số tiết
    objectives: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    page_label: Mapped[str | None] = mapped_column(String(64), nullable=True)

    curriculum = relationship("Curriculum", back_populates="items")

    def __str__(self) -> str:
        return self.lesson_title
