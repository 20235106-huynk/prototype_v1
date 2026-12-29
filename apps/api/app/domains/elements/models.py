import enum
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, Enum, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.core.database import Base, TimestampMixin


class ElementKind(str, enum.Enum):
    STICKER = "sticker"
    CHARACTER = "character"
    SCENE = "scene"
    MOTIF = "motif"


class ElementStatus(str, enum.Enum):
    AUTO = "auto"
    VERIFIED = "verified"
    HIDDEN = "hidden"


class VisualElement(TimestampMixin, Base):
    """Hình minh họa sinh bằng AI lưu lại để tái sử dụng giữa các bài giảng."""

    __tablename__ = "visual_elements"
    __table_args__ = (
        Index(
            "ix_visual_elements_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_visual_elements_subject_pack_status", "subject_pack", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    subject_pack: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[ElementKind] = mapped_column(
        Enum(
            ElementKind,
            name="visual_element_kind",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
    )
    concept_key: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    tags: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    prompt_used: Mapped[str] = mapped_column(Text, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    has_alpha: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(settings.EMBEDDING_DIM), nullable=True
    )
    usage_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    status: Mapped[ElementStatus] = mapped_column(
        Enum(
            ElementStatus,
            name="visual_element_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=ElementStatus.AUTO,
        server_default="auto",
    )
    is_public: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    def __str__(self) -> str:
        return self.title
