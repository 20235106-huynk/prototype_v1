import enum
import uuid
from datetime import date

from sqlalchemy import Boolean, Date, Enum, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class UserRole(str, enum.Enum):
    USER = "user"
    ADMIN = "admin"


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", values_callable=lambda x: [e.value for e in x]),
        default=UserRole.USER,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    session_version: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    credit_balance: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_preview_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    preview_quota_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    daily_extraction_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extraction_quota_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Lượt dàn ý và lời đọc đã dùng trong ngày deleted_runs_date của các bài đã xóa. Bài còn thì
    # đếm theo lecture_jobs (free_runs_left).
    deleted_outline_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deleted_narration_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deleted_runs_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    materials = relationship("LearningMaterial", back_populates="user", cascade="all, delete-orphan")
    lectures = relationship("Lecture", back_populates="user", cascade="all, delete-orphan")
    lecture_jobs = relationship("LectureJob", back_populates="user", cascade="all, delete-orphan")
    custom_packs = relationship("CustomSubjectPack", back_populates="user", cascade="all, delete-orphan")
    credit_transactions = relationship(
        "CreditTransaction",
        foreign_keys="CreditTransaction.user_id",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def revoke_sessions(self) -> None:
        # Dùng biểu thức SQL để hai lần tăng cùng lúc không bị mất một lần.
        self.session_version = User.session_version + 1

    def __str__(self) -> str:
        return f"{self.email} ({self.role.value})"
