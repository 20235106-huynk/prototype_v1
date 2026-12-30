import enum
import uuid
from typing import Any

from sqlalchemy import (
    Boolean,
    ColumnElement,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    and_,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.hybrid import hybrid_property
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
    slide_blueprint_rules: Mapped[str] = mapped_column(Text, nullable=False)
    teacher_style_guidelines: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_layouts: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    critic_rubric: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    # Khung tiết, đầu vào nên có, đầu ra phải có. Cấu trúc: SubjectStandards (standards_check.py).
    standards_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Thiết kế riêng của môn (spec/04 mục 4.2): khối slide ưu tiên, phong cách vẽ hình, họa tiết nền.
    preferred_elements: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    visual_style_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    background_motif: Mapped[str] = mapped_column(String(32), nullable=False, default="none")
    default_theme_name: Mapped[str] = mapped_column(
        String(32), nullable=False, default="academic_dark"
    )
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    user = relationship("User", back_populates="custom_packs")

    def __str__(self) -> str:
        return f"{self.name} ({self.slug})"


class LectureStatus(str, enum.Enum):
    """Mốc xa nhất mà bài đã tới. Không lùi, và không có trạng thái lỗi."""

    DRAFT = "draft"
    OUTLINE_READY = "outline_ready"
    SLIDES_READY = "slides_ready"


class RunKind(str, enum.Enum):
    """Loại việc mà một lần chạy làm."""

    OUTLINE = "outline"
    SLIDES = "slides"
    SLIDE_REWRITE = "slide_rewrite"
    IMAGE = "image"
    NARRATION = "narration"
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
    # Ba trạng thái kết thúc. Các trạng thái ở trên là "đang hoạt động".
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


def _enum_column_type(enum_class: type[enum.Enum], name: str) -> Enum:
    """Kiểu enum của PostgreSQL, lưu giá trị chữ thường (không lưu tên hằng)."""
    return Enum(enum_class, name=name, values_callable=lambda x: [e.value for e in x])


class Lecture(TimestampMixin, Base):
    """Bài giảng: những gì thuộc về giáo viên. Tiến độ và lỗi nằm ở LectureJob."""

    __tablename__ = "lectures"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    material_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("learning_materials.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    # Khoảng trang của tài liệu dùng cho bài này. Để trống là dùng cả file.
    source_page_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_page_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Chỉ để biết bài được điền sẵn từ đâu. Nội dung đã chép sang bài, xóa chương trình không sao.
    curriculum_item_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("curriculum_items.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    # Bài gốc, nếu bài này được nhân bản.
    source_lecture_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lectures.id", ondelete="SET NULL"), index=True, nullable=True
    )

    # Thông tin tiết dạy.
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    grade_level: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    teaching_goals: Mapped[str] = mapped_column(Text, nullable=False, default="")
    objectives: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    subject_pack: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
    # Phiên bản gói môn lúc soạn slide; trống khi bài dùng gói kiểu cũ (spec/decisions/008).
    pack_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lesson_type_id: Mapped[str] = mapped_column(
        String(64), nullable=False, default="", server_default=""
    )
    # Số phút giáo viên chia cho từng hoạt động: mã hoạt động → phút. Trống là chia theo gói.
    activity_minutes: Mapped[dict[str, int]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    ability_level: Mapped[str] = mapped_column(
        String(16), nullable=False, default="standard", server_default="standard"
    )
    # Tùy chọn riêng của môn: mã tùy chọn → giá trị.
    pack_options: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="vi")
    include_images: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    status: Mapped[LectureStatus] = mapped_column(
        _enum_column_type(LectureStatus, "lecture_status"),
        nullable=False,
        default=LectureStatus.DRAFT,
    )
    # Danh sách OutlineSection (schemas.py).
    outline_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    outline_source_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # SlideDeckSpec (media/slide_spec.py). Bản trước được giữ để khôi phục cả bộ slide;
    # từng slide giữ previous_slide riêng cho slide_rewrite.
    deck_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    slides_source_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    deck_previous_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # RenderOptions (schemas.py).
    render_options: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Tăng mỗi lần lưu, để hai tab không ghi đè nhau.
    content_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Để trống nghĩa là link chia sẻ đang tắt.
    share_token: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)

    user = relationship("User", back_populates="lectures")
    material = relationship("LearningMaterial", back_populates="lectures")
    jobs = relationship("LectureJob", back_populates="lecture", cascade="all, delete-orphan")

    def __str__(self) -> str:
        return self.title


class LectureJob(TimestampMixin, Base):
    """Một lần chạy AI của một bài giảng, có tiến độ, chi phí và lỗi của riêng nó."""

    __tablename__ = "lecture_jobs"
    __table_args__ = (
        # Mỗi bài chỉ có một lần chạy đang hoạt động, để bấm đúp không bị trừ tiền hai lần.
        Index(
            "uq_lecture_jobs_active_run",
            "lecture_id",
            unique=True,
            postgresql_where=text("status NOT IN ('completed', 'failed', 'cancelled')"),
        ),
        # Để đếm lượt miễn phí trong ngày.
        Index("ix_lecture_jobs_user_kind_created", "user_id", "kind", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    lecture_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lectures.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kind: Mapped[RunKind] = mapped_column(_enum_column_type(RunKind, "run_kind"), nullable=False)
    status: Mapped[LectureJobStatus] = mapped_column(
        _enum_column_type(LectureJobStatus, "lecture_job_status"),
        default=LectureJobStatus.QUEUED,
        index=True,
        nullable=False,
    )
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    credit_cost: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Đầu vào của lần chạy.
    # Các slide cần làm (slide_rewrite, image, narration).
    target_slide_ids: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    # Đầu vào riêng của từng loại: gợi ý hình giáo viên đã sửa, cờ "Tạo nhanh",
    # các slide cho phép viết đè lời đọc. Worker ghi thêm phần đã làm xong: image_keys, voiced;
    # và retried khi đã dùng lượt tự chạy lại vì lỗi tạm thời.
    run_input: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Video: bản chụp slide lúc bấm nút. Slides: bản nháp SlidesDraft để ARQ chạy lại đi tiếp, chưa
    # phải slide của bài nên không trả ra API; lần chạy xong, lỗi hay bị dừng thì xóa.
    deck_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Chỉ dùng cho video: dấu vết để biết video đã cũ, giọng đọc.
    input_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    voice: Mapped[str | None] = mapped_column(String(64), nullable=True)
    render_options: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    # Kết quả.
    agent_trace: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    video_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    video_chapters: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    user = relationship("User", back_populates="lecture_jobs")
    lecture = relationship("Lecture", back_populates="jobs")
    credit_transactions = relationship("CreditTransaction", back_populates="lecture_job")

    # Một điều kiện viết hai lần, cho bản ghi đã nạp và cho câu truy vấn: sửa thì sửa cả hai.
    @hybrid_property
    def has_video(self) -> bool:
        """Lần dựng video đã thành công. Video hiện tại của bài là lần mới nhất như vậy."""
        return (
            self.kind == RunKind.VIDEO
            and self.status == LectureJobStatus.COMPLETED
            and self.video_key is not None
        )

    @has_video.inplace.expression
    @classmethod
    def _has_video_sql(cls) -> ColumnElement[bool]:
        return and_(
            cls.kind == RunKind.VIDEO,
            cls.status == LectureJobStatus.COMPLETED,
            cls.video_key.is_not(None),
        )

    def __str__(self) -> str:
        return f"{self.kind.value} [{self.status.value}]"
