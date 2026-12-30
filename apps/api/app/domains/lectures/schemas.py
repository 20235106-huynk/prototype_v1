"""Dữ liệu vào và ra của API /lectures, /share, /packs (spec/06).

Kiểu TypeScript tương ứng: packages/design-system/src/types/lecture.ts và slide.ts.
"""

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import UploadFile
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    field_validator,
    model_validator,
)

from app.core.config import settings
from app.domains.lectures.models import LectureJobStatus, LectureStatus, RunKind
from app.domains.lectures.standards_check import SubjectStandards
from app.domains.pronunciations.schemas import MAX_READING_LENGTH, MAX_TERM_LENGTH
from app.domains.pronunciations.text import normalize_reading, normalize_term
from app.media.figures import Figure
from app.media.slide_spec import (
    MAX_PAUSE_SEC,
    MAX_SLIDE_ELEMENTS,
    BackgroundMotif,
    BloomLevel,
    Caption,
    SlideDeckSpec,
    SlideElement,
    SlideLayout,
    SlideThemeName,
    all_element_types,
)
from app.ports.contract import LessonType, PackOption

AbilityLevel = Literal["support", "standard", "advanced"]
# Giữ đúng kiểu: True không thành 1, "3" không thành 3.
PackKey = Annotated[str, Field(min_length=1, max_length=64)]
StrictOptionValue = StrictBool | StrictInt | Annotated[str, Field(strict=True, max_length=200)]

# --- Tùy chọn trình bày -------------------------------------------------------------------------


class SlideCustomization(BaseModel):
    theme_name: SlideThemeName | None = None
    # Để trống: AI soạn dần tới khi đủ nội dung. Có số: giáo viên muốn đúng chừng đó slide.
    # Trần MAX_DECK_SLIDES kiểm tra ở API, để hạ trần không làm bài cũ mở không nổi.
    target_slide_count: int | None = Field(default=None, ge=1)
    detail_level: Literal["concise", "balanced", "detailed"] = "balanced"
    show_citations: bool = True


class VideoCustomization(BaseModel):
    voice: str = Field(default="vi-female-1", max_length=64)
    speech_rate: float = Field(default=1.0, ge=0.75, le=1.35)
    resolution: Literal["720p", "1080p"] = "1080p"
    animation_style: Literal["smooth", "minimal", "none"] = "smooth"
    include_subtitles: bool = True


class RenderOptions(BaseModel):
    slide: SlideCustomization = Field(default_factory=SlideCustomization)
    video: VideoCustomization = Field(default_factory=VideoCustomization)


# --- Gói môn học --------------------------------------------------------------------------------


class GeneratePackDraftRequest(BaseModel):
    subject_name: str = Field(min_length=2, max_length=140)
    target_audience: str = Field(
        default="Sinh viên / Người tự học", min_length=2, max_length=160
    )
    teaching_notes: str = Field(default="", max_length=2000)
    language: str = Field(default="vi", max_length=16)


class SubjectPackDraft(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    description: str = Field(default="", max_length=500)
    pedagogical_framework: str = Field(min_length=2, max_length=180)
    competency_standards: list[str] = Field(min_length=1, max_length=8)
    slide_blueprint_rules: str = Field(min_length=10, max_length=1500)
    teacher_style_guidelines: str = Field(min_length=10, max_length=1500)
    preferred_layouts: list[SlideLayout] = Field(min_length=1, max_length=8)
    critic_rubric: list[str] = Field(min_length=1, max_length=8)
    default_theme_name: SlideThemeName = "academic_dark"
    # Khi sửa gói, trường nào không gửi thì giữ giá trị đang có.
    preferred_elements: list[str] = Field(default_factory=list, max_length=19)
    visual_style_prompt: str = Field(default="", max_length=1000)
    background_motif: BackgroundMotif = "none"
    # None khi sửa gói nghĩa là giữ tiêu chuẩn đang có.
    standards: SubjectStandards | None = None

    @field_validator("preferred_elements")
    @classmethod
    def _known_elements(cls, names: list[str]) -> list[str]:
        if unknown := set(names) - all_element_types():
            raise ValueError(f"Không có loại khối: {', '.join(sorted(unknown))}.")
        return names


class SaveCustomPackRequest(SubjectPackDraft):
    is_public: bool = False


class SubjectPackResponse(BaseModel):
    id: str
    name: str
    description: str
    pedagogical_framework: str
    competency_standards: list[str]
    slide_blueprint_rules: str
    teacher_style_guidelines: str
    preferred_layouts: list[str]
    critic_rubric: list[str]
    default_theme_name: SlideThemeName
    preferred_elements: list[str]
    visual_style_prompt: str
    background_motif: BackgroundMotif
    standards: SubjectStandards
    lesson_types: list[LessonType] = Field(default_factory=list)
    options: list[PackOption] = Field(default_factory=list)
    source: Literal["builtin", "custom"] = "builtin"
    is_public: bool = True
    is_owned: bool = False


# --- Tạo và sửa bài giảng -----------------------------------------------------------------------


class CreateLectureRequest(BaseModel):
    """Tạo bài nháp. Cho phép chưa gắn học liệu; chưa chạy AI, chưa trừ credit."""

    material_id: UUID | None = None
    source_page_start: int | None = Field(default=None, ge=1)
    source_page_end: int | None = Field(default=None, ge=1)
    # Có curriculum_item_id thì tên bài, lớp, yêu cầu cần đạt, thời lượng và khoảng trang không
    # gửi lên được chép từ chương trình.
    curriculum_item_id: UUID | None = None
    title: str | None = Field(default=None, max_length=200)
    grade_level: str = Field(default="", max_length=80)
    duration_minutes: int = Field(default=45, ge=5, le=240)
    teaching_goals: str = Field(default="", max_length=2000)
    objectives: list[str] = Field(default_factory=list)
    subject_pack: str = Field(default="general", max_length=64)
    lesson_type_id: str = Field(default="", max_length=64)
    activity_minutes: dict[PackKey, StrictInt] = Field(default_factory=dict, max_length=20)
    ability_level: AbilityLevel = "standard"
    pack_options: dict[PackKey, StrictOptionValue] = Field(default_factory=dict, max_length=20)
    language: str = Field(default="vi", max_length=16)
    include_images: bool = True
    render_options: RenderOptions = Field(default_factory=RenderOptions)


class UpdateLectureRequest(BaseModel):
    """Sửa thông tin tiết dạy. Trường không gửi thì giữ nguyên."""

    content_version: int
    material_id: UUID | None = None
    curriculum_item_id: UUID | None = None
    source_page_start: int | None = Field(default=None, ge=1)
    source_page_end: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    grade_level: str | None = Field(default=None, max_length=80)
    duration_minutes: int | None = Field(default=None, ge=5, le=240)
    teaching_goals: str | None = Field(default=None, max_length=2000)
    objectives: list[str] | None = None
    subject_pack: str | None = Field(default=None, max_length=64)
    lesson_type_id: str | None = Field(default=None, max_length=64)
    activity_minutes: dict[PackKey, StrictInt] | None = Field(default=None, max_length=20)
    ability_level: AbilityLevel | None = None
    pack_options: dict[PackKey, StrictOptionValue] | None = Field(default=None, max_length=20)
    language: str | None = Field(default=None, max_length=16)
    include_images: bool | None = None
    render_options: RenderOptions | None = None


# --- Dàn ý --------------------------------------------------------------------------------------


class OutlineSection(BaseModel):
    """Một phần của tiết dạy. Lưu thành danh sách trong lectures.outline_json."""

    title: str = Field(min_length=1, max_length=200)
    activity: str = ""  # ví dụ opening, knowledge, practice, application
    learning_goal: str = ""
    objectives: list[str] = Field(default_factory=list)  # yêu cầu cần đạt phần này phụ trách
    minutes: int = Field(ge=0)
    # Để trống: soạn tới khi đủ ý. Có số: giáo viên đã đặt trước.
    slide_count: int | None = Field(default=None, ge=1)
    source_section_ids: list[str] = Field(default_factory=list)


class SaveOutlineRequest(BaseModel):
    content_version: int
    sections: list[OutlineSection] = Field(min_length=1)


# --- Slide, hình, lời đọc, video ----------------------------------------------------------------


class SlideInput(BaseModel):
    """Một slide giáo viên gửi lên khi lưu. Chỉ có nội dung.

    Không nhận figure: sửa thông số hình qua PUT .../figure để hình luôn khớp thông số.
    Không nhận URL hay key của hình, âm thanh (worker sẽ tải địa chỉ đó, kể cả địa chỉ nội bộ),
    cũng không nhận kết quả đối chiếu. Máy chủ giữ các trường đó theo slide_id.
    Số thứ tự slide lấy theo vị trí trong danh sách.
    """

    slide_id: str | None = Field(default=None, max_length=64)  # để trống là slide mới
    layout: SlideLayout = "bullets"
    title: str = Field(min_length=1, max_length=160)
    subtitle: str | None = Field(default=None, max_length=240)
    bloom_level: BloomLevel = "understand"
    bullets: list[str] = Field(default_factory=list, max_length=8)
    left_column: list[str] = Field(default_factory=list, max_length=6)
    right_column: list[str] = Field(default_factory=list, max_length=6)
    formula_latex: str | None = None
    code_block: str | None = None
    code_language: str | None = Field(default=None, max_length=32)
    callout: str | None = Field(default=None, max_length=280)
    image_prompt: str | None = None
    image_hint: str | None = None
    # Không gửi (web bản cũ) thì giữ các khối đang có; muốn xóa hết thì gửi danh sách rỗng.
    elements: list[SlideElement] | None = Field(default=None, max_length=MAX_SLIDE_ELEMENTS)
    speaker_notes: str = ""
    narration_script: str = ""
    pause_after_sec: float | None = Field(
        default=None, ge=0.0, le=MAX_PAUSE_SEC, allow_inf_nan=False
    )
    hidden_from_video: bool | None = None
    teacher_reviewed: bool = False  # nút "Tôi đã kiểm tra"
    narration_confirmed: bool = False  # nút xác nhận lời đọc cũ vẫn đúng


class SaveDeckRequest(BaseModel):
    content_version: int
    deck_title: str = Field(min_length=1, max_length=200)
    theme_name: SlideThemeName | None = None  # để trống là giữ màu hiện tại
    slides: list[SlideInput] = Field(min_length=1, max_length=settings.MAX_DECK_SLIDES)


class ImageRequestItem(BaseModel):
    slide_id: str = Field(max_length=64)
    image_prompt: str | None = Field(default=None, max_length=1000)  # gợi ý giáo viên đã sửa
    kind: Literal["scene", "sticker"] = "scene"


class CreateImagesRequest(BaseModel):
    """Tạo hình AI cho các khung chờ đã chọn."""

    slides: list[ImageRequestItem] = Field(min_length=1, max_length=settings.MAX_DECK_SLIDES)

    @field_validator("slides")
    @classmethod
    def _no_duplicate_slide(cls, slides: list[ImageRequestItem]) -> list[ImageRequestItem]:
        # Trùng slide là thu tiền hai lần cho một hình.
        if len({item.slide_id for item in slides}) != len(slides):
            raise ValueError("Mỗi slide chỉ được chọn một lần.")
        return slides


class AttachImageForm(BaseModel):
    """Gắn hình cho một slide: tải hình lên, chọn hình trong tài liệu, hoặc chọn từ kho."""

    file: UploadFile | None = None
    material_image_id: UUID | None = None
    element_id: UUID | None = None

    @model_validator(mode="after")
    def _exactly_one_source(self) -> "AttachImageForm":
        chosen = sum(
            source is not None for source in (self.file, self.material_image_id, self.element_id)
        )
        if chosen != 1:
            raise ValueError(
                "Hãy chọn đúng một: tải hình lên, hình trong tài liệu hoặc hình từ kho."
            )
        return self


class UpdateFigureRequest(BaseModel):
    """Thông số mới của hình khoa học. Thông số sai thì 422 kèm tên trường."""

    content_version: int
    figure: Figure


class RunRequest(BaseModel):
    """Phần chung của các lệnh AI có phí thay đổi được (hạn mức ngày, phần video phải làm lại)."""

    # Số credit giáo viên vừa đồng ý. Phí thật khác đi (tab khác vừa dùng hết lượt miễn phí, slide
    # vừa đổi) thì 409 cost_changed, không trừ tiền.
    expected_cost: int | None = None


class NarrationRequest(RunRequest):
    """Viết lời đọc cho slide còn thiếu hoặc đã cũ."""

    # Slide có lời đọc giáo viên sửa tay mà giáo viên cho phép AI viết đè.
    overwrite_slide_ids: list[str] = Field(default_factory=list)


class NarrationPreviewTrial(BaseModel):
    """Cách đọc chưa lưu để nghe thử câu đầu tiên chứa từ đó."""

    term: str
    reading: str

    @field_validator("term")
    @classmethod
    def validate_term(cls, value: str) -> str:
        cleaned = normalize_term(value)
        if not 1 <= len(cleaned) <= MAX_TERM_LENGTH:
            raise ValueError(f"Từ cần có độ dài từ 1 đến {MAX_TERM_LENGTH} ký tự.")
        return cleaned

    @field_validator("reading")
    @classmethod
    def validate_reading(cls, value: str) -> str:
        cleaned = normalize_reading(value)
        if cleaned is None:
            raise ValueError("Cách đọc không được để trống.")
        if len(cleaned) > MAX_READING_LENGTH:
            raise ValueError(f"Cách đọc không được vượt quá {MAX_READING_LENGTH} ký tự.")
        return cleaned


class NarrationPreviewRequest(RunRequest):
    slide_id: str = Field(max_length=64)
    voice: str = Field(default="vi-female-1", max_length=64)
    speech_rate: float = Field(default=1.0, ge=0.75, le=1.35)
    trial: NarrationPreviewTrial | None = None
    # Chỉ nghe câu này, đúng chữ trong SceneAudio.sentences. Để trống là nghe cả slide.
    sentence: str | None = Field(default=None, min_length=1, max_length=5000)
    reread: bool = False  # tạo giọng mới cho câu dù đã có

    @model_validator(mode="after")
    def check_target(self) -> Self:
        if self.trial is not None and self.sentence is not None:
            raise ValueError("Không gửi trial cùng sentence.")
        if self.reread and self.sentence is None:
            raise ValueError("Đọc lại thì phải chọn câu.")
        return self


class NarrationPreviewResponse(BaseModel):
    slide_id: str
    audio_url: str


class SentenceAudio(BaseModel):
    """Một câu trong lời đọc; giọng của nó là đoạn start–end trong audio_url."""

    text: str
    audio_url: str | None = None
    start: float | None = None
    end: float | None = None


class SceneAudio(BaseModel):
    """Giọng đọc đã lưu của một slide, nếu khớp cấu hình và lời đọc hiện tại."""

    slide_id: str
    audio_url: str | None = None
    duration_sec: float | None = None
    captions: list[Caption] | None = None
    sentences: list[SentenceAudio] = Field(default_factory=list)


class SceneAudioResponse(BaseModel):
    scenes: list[SceneAudio]


class CreateVideoRequest(VideoCustomization, RunRequest):
    """Giọng đọc và tùy chọn video lúc bấm dựng."""


class VideoUpdatePlan(BaseModel):
    """Phần phải làm lại nếu cập nhật video (spec/11, mục "Cập nhật video")."""

    rewrite_slide_ids: list[str] = Field(default_factory=list)  # phải viết lại lời đọc
    revoice_slide_ids: list[str] = Field(default_factory=list)  # phải đọc lại giọng
    cost: int


class DailyFreeQuota(BaseModel):
    """Số lượt miễn phí còn lại trong ngày UTC của tài khoản."""

    curriculum_extractions: int
    outline_runs: int
    narration_runs: int
    narration_previews: int


class LectureEstimate(BaseModel):
    """Chi phí dự kiến. Web chỉ hiển thị, không tự tính tiền."""

    outline_cost: int = 0
    slides_cost: int
    slide_rewrite_cost: int
    image_cost_per_slide: int
    narration_cost: int = 0
    preview_cost: int = 0
    daily_free_remaining: DailyFreeQuota
    missing_image_slide_ids: list[str] = Field(default_factory=list)
    video_cost: int  # phí nếu bấm dựng hoặc cập nhật video bây giờ
    video_update: VideoUpdatePlan | None = None  # None khi chưa có video nào
    max_deck_slides: int
    image_generation_enabled: bool = True


# --- Chia sẻ ------------------------------------------------------------------------------------


class ShareLink(BaseModel):
    share_token: str
    url: str


class VideoChapter(BaseModel):
    """Mốc thời gian một phần/slide trong video chia sẻ."""

    title: str
    start_sec: float = Field(ge=0.0)


class SharedVideo(BaseModel):
    """Thứ duy nhất học sinh thấy khi mở link."""

    title: str
    video_url: str
    chapters: list[VideoChapter] = Field(default_factory=list)


# --- Bài giảng và lần chạy trả về ---------------------------------------------------------------


class LectureRun(BaseModel):
    """Một lần AI chạy cho một bài giảng (bảng lecture_jobs)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lecture_id: UUID
    kind: RunKind
    status: LectureJobStatus
    progress: int
    credit_cost: int
    target_slide_ids: list[str] | None = None
    agent_trace: list[dict] | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class RunAccepted(BaseModel):
    """Câu trả lời của mọi lệnh chạy AI (202)."""

    job: LectureRun


class ConflictDetail(BaseModel):
    """Nội dung "detail" của lỗi 409, để web biết phải làm gì."""

    code: Literal[
        "run_active",  # bài đang có lần chạy khác
        "content_locked",  # AI đang ghi nội dung nên không lưu được
        "version_conflict",  # content_version đã cũ, cần tải bản mới
        "not_ready",  # chưa đủ điều kiện cho bước này
        "narration_not_ready",  # còn slide thiếu lời đọc hoặc lời đọc đã cũ
        "cost_changed",  # phí thật khác số giáo viên đã đồng ý
        "material_in_use",  # tài liệu còn bài giảng dùng nên chưa xóa được
        "curriculum_unavailable",  # bài trong chương trình không còn gắn được nữa
        "term_not_found",  # lời đọc của slide không chứa từ cần nghe thử
        "sentence_not_found",  # câu cần nghe không còn trong lời đọc đã lưu
    ]
    message: str
    slide_ids: list[str] | None = None


class LectureSummary(BaseModel):
    """Một dòng trong danh sách bài giảng."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    material_id: UUID | None = None
    title: str
    grade_level: str
    duration_minutes: int
    subject_pack: str
    language: str
    status: LectureStatus
    has_video: bool = False
    active_run: LectureRun | None = None
    last_failed_run: LectureRun | None = None
    created_at: datetime
    updated_at: datetime


class LectureVideo(BaseModel):
    """Video thành công gần nhất của bài."""

    job_id: UUID
    video_url: str
    created_at: datetime
    chapters: list[VideoChapter] = Field(default_factory=list)


class SourceSection(BaseModel):
    """Một mục tài liệu của bài, để hiện trang nguồn của từng phần trong dàn ý."""

    model_config = ConfigDict(from_attributes=True)

    section_code: str
    heading: str
    page_start: int | None = None  # None: tài liệu không chia trang
    page_end: int | None = None


class SlideSource(SourceSection):
    """Một mục tài liệu mà slide tham chiếu, kèm nội dung gốc."""

    content: str


class CancelledRun(LectureRun):
    """Kết quả của nút Dừng."""

    refunded_credits: int  # tổng số credit đã hoàn cho lần chạy này


class SlideUncheckedTerms(BaseModel):
    """Từ viết tắt hoặc từ nước ngoài chưa có trong danh sách cách đọc của giáo viên."""

    slide_id: str
    terms: list[str] = Field(default_factory=list)


class LectureDetail(LectureSummary):
    """Toàn bộ một bài giảng: GET /lectures/{id} và sự kiện SSE "snapshot"."""

    include_images: bool
    teaching_goals: str
    objectives: list[str] = Field(default_factory=list)
    lesson_type_id: str = ""
    activity_minutes: dict[str, int] = Field(default_factory=dict)
    ability_level: AbilityLevel = "standard"
    pack_options: dict[str, StrictOptionValue] = Field(default_factory=dict)
    source_page_start: int | None = None
    source_page_end: int | None = None
    curriculum_item_id: UUID | None = None
    # Chương trình chứa bài trên. Có mã không có nghĩa là còn quyền xem chương trình đó.
    curriculum_id: UUID | None = None
    source_lecture_id: UUID | None = None
    outline: list[OutlineSection] | None = None
    outline_outdated: bool = False
    source_sections: list[SourceSection] = Field(default_factory=list)
    # Thời gian thường mất của lần đang chạy. None: không có lần chạy hoặc chưa đủ dữ liệu.
    active_run_typical_seconds: int | None = None
    deck: SlideDeckSpec | None = None
    slides_outdated: bool = False
    has_previous_deck: bool = False
    content_version: int
    render_options: RenderOptions | None = None
    latest_video: LectureVideo | None = None
    video_outdated: bool = False
    missing_narration_slide_ids: list[str] = Field(default_factory=list)
    stale_narration_slide_ids: list[str] = Field(default_factory=list)
    symbol_narration_slide_ids: list[str] = Field(default_factory=list)  # lời đọc còn ký hiệu
    unchecked_terms: list[SlideUncheckedTerms] = Field(default_factory=list)
    narration_previews_left: int  # số lượt nghe thử miễn phí còn lại hôm nay của tài khoản
    share_token: str | None = None
    missing_inputs: list[str] = Field(default_factory=list)  # tài liệu nên có mà thiếu
    missing_outputs: list[str] = Field(default_factory=list)  # slide phải có mà thiếu


# --- Sự kiện SSE (spec/06 mục 3). Sự kiện "snapshot" gửi nguyên LectureDetail. ------------------


class PlanChunkEvent(BaseModel):
    job_id: UUID
    delta: str


class AgentEvent(BaseModel):
    job_id: UUID
    agent: str
    action: str
    detail: str
    score: float | None = None
    issues: list[str] | None = None


class ProgressEvent(BaseModel):
    job_id: UUID
    kind: RunKind
    status: LectureJobStatus
    progress: int
    message: str | None = None


class CompletedEvent(BaseModel):
    job_id: UUID
    kind: RunKind
    status: Literal["completed"] = "completed"
    progress: Literal[100] = 100


class FailedEvent(BaseModel):
    job_id: UUID
    kind: RunKind
    status: Literal["failed"] = "failed"
    error: str


class CancelledEvent(BaseModel):
    job_id: UUID
    kind: RunKind
    status: Literal["cancelled"] = "cancelled"
    refunded: int
