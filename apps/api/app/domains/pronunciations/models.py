import uuid

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin


class Pronunciation(TimestampMixin, Base):
    """Cách đọc riêng do từng tài khoản giáo viên lưu cho từ viết tắt hoặc từ nước ngoài."""

    __tablename__ = "pronunciations"
    __table_args__ = (
        UniqueConstraint("user_id", "term_key", name="uq_pronunciations_user_term_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    term: Mapped[str] = mapped_column(String(120), nullable=False)
    term_key: Mapped[str] = mapped_column(String(120), nullable=False)
    reading: Mapped[str | None] = mapped_column(String(200), nullable=True)

    def __str__(self) -> str:
        return self.term
