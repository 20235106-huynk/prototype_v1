from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domains.lectures.models import LectureJobStatus, LectureOutputMode
from app.media.slide_spec import SlideDeckSpec, SlideLayout, SlideThemeName


class SlideCustomization(BaseModel):
    theme_name: SlideThemeName | None = None
    target_slide_count: int = Field(default=6, ge=3, le=30)
    detail_level: Literal["concise", "balanced", "detailed"] = "balanced"
    show_citations: bool = True


class VideoCustomization(BaseModel):
    speech_rate: float = Field(default=1.0, ge=0.75, le=1.35)
    resolution: Literal["720p", "1080p"] = "1080p"
    animation_style: Literal["smooth", "minimal", "none"] = "smooth"
    include_subtitles: bool = True


class RenderOptions(BaseModel):
    slide: SlideCustomization = Field(default_factory=SlideCustomization)
    video: VideoCustomization = Field(default_factory=VideoCustomization)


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
    source: Literal["builtin", "custom"] = "builtin"
    is_public: bool = True
    is_owned: bool = False


class CreateLectureRequest(BaseModel):
    material_id: UUID
    title: str | None = Field(default=None, max_length=255)
    subject_pack: str = Field(default="general", max_length=64)
    output_mode: LectureOutputMode = LectureOutputMode.VIDEO
    include_images: bool = True
    language: str = Field(default="vi", max_length=16)
    voice: str = Field(default="vi-female-1", max_length=64)
    render_options: RenderOptions = Field(default_factory=RenderOptions)


class UpdateDeckAndRerenderRequest(BaseModel):
    deck: SlideDeckSpec
    output_mode: LectureOutputMode | None = None
    voice: str | None = Field(default=None, max_length=64)
    render_options: RenderOptions | None = None


class LectureJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    material_id: UUID
    title: str
    subject_pack: str = "general"
    output_mode: LectureOutputMode
    include_images: bool
    language: str
    voice: str
    status: LectureJobStatus
    progress: int
    credit_cost: int
    lesson_plan_md: str | None = None
    deck_json: dict[str, Any] | None = None
    render_options: dict[str, Any] | None = None
    agent_trace: list[dict[str, Any]] | None = None
    slide_html_url: str | None = None
    slide_image_urls: list[str] = Field(default_factory=list)
    video_url: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
