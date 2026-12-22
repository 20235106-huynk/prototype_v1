import enum
import uuid
from typing import Any

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class CustomSubjectPack(TimestampMixin, Base):
    """User-created (or admin-shared) subject pack generated with help from the self-hosted LLM."""

    __tablename__ = "subject_packs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    pedagogical_framework: Mapped[str] = mapped_column(String(180), nullable=False)
    competency_standards: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    # TODO(PR-FLOW-01): Thêm cột standards_json (khung tiết, đầu vào, đầu ra). Migration 0004.
    slide_blueprint_rules: Mapped[str] = mapped_column(Text, nullable=False)
    teacher_style_guidelines: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_layouts: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    critic_rubric: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    # TODO(PR-DS-02): Thêm 3 cột preferred_elements, visual_style_prompt, background_motif.
    # Migration 0008_extend_subject_packs_design_preset.
    default_theme_name: Mapped[str] = mapped_column(
        String(32), nullable=False, default="academic_dark"
    )
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    user = relationship("User", back_populates="custom_packs")

    def __str__(self) -> str:
        return f"{self.name} ({self.slug})"


# TODO(PR-FLOW-01): Thêm bảng Lecture (lectures) giữ nội dung của giáo viên: thông tin bài, dàn ý,
# slide, trang nguồn, share_token, content_version... Migration 0004; job cũ tách thành bài + lần
# chạy.
# TODO(PR-FLOW-01): Thêm kiểu loại lần chạy: outline, slides, slide_rewrite, image, narration,
# video.
class LectureOutputMode(str, enum.Enum):
    SLIDES = "slides"
    VIDEO = "video"


class LectureJobStatus(str, enum.Enum):
    QUEUED = "queued"
    ANALYZING = "analyzing"
    PLANNING = "planning"
    GENERATING_DECK = "generating_deck"
    GENERATING_IMAGES = "generating_images"
    RENDERING_SLIDES = "rendering_slides"
    SYNTHESIZING_AUDIO = "synthesizing_audio"
    ASSEMBLING_VIDEO = "assembling_video"
    # TODO(PR-FLOW-01): Thêm trạng thái cancelled (migration 0004).
    COMPLETED = "completed"
    FAILED = "failed"


# TODO(PR-FLOW-01): Bảng này chỉ còn là một lần chạy. Thêm chỉ mục duy nhất trên lecture_id cho job
# chưa kết thúc (NOT IN completed, failed, cancelled) để mỗi bài chỉ có một lần chạy.
class LectureJob(TimestampMixin, Base):
    __tablename__ = "lecture_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # TODO(PR-FLOW-01): Thêm lecture_id và kind cho mỗi lần chạy (migration 0004).
    material_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("learning_materials.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    subject_pack: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    output_mode: Mapped[LectureOutputMode] = mapped_column(
        Enum(
            LectureOutputMode,
            name="lecture_output_mode",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=LectureOutputMode.VIDEO,
        nullable=False,
    )
    include_images: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="vi", nullable=False)
    voice: Mapped[str] = mapped_column(String(64), default="vi-female-1", nullable=False)
    status: Mapped[LectureJobStatus] = mapped_column(
        Enum(
            LectureJobStatus,
            name="lecture_job_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=LectureJobStatus.QUEUED,
        index=True,
        nullable=False,
    )
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    credit_cost: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    lesson_plan_md: Mapped[str | None] = mapped_column(Text, nullable=True)
    # TODO(PR-FLOW-01): Thêm deck_snapshot, input_hash, target_slide_ids. Nội dung bài (deck_json,
    # deck_previous_json) chuyển sang bảng lectures.
    deck_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    render_options: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    agent_trace: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    slide_html_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    slide_image_keys: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    video_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    user = relationship("User", back_populates="lecture_jobs")
    material = relationship("LearningMaterial", back_populates="lecture_jobs")
    credit_transactions = relationship("CreditTransaction", back_populates="lecture_job")

    def __str__(self) -> str:
        return f"{self.title} [{self.status.value}]"
