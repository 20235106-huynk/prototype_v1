"""Hợp đồng của các cổng: gói môn nhận gì và phải trả gì.

Gói môn không nhận phiên database, credit hay bài giảng thật, chỉ nhận bản chép chỉ đọc.
Đổi hợp đồng làm gói cũ không chạy được thì tăng PORTS_VERSION.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

if TYPE_CHECKING:
    # slide_spec đọc danh sách khối qua cổng, nên chỉ import kiểu để khỏi vòng lặp.
    from app.media.element_outline import ElementOutline
    from app.media.slide_spec import ElementPart, SlideDeckSpec, SlideSpec

PORTS_VERSION = 1

ActivityRole = Literal["opening", "knowledge", "practice", "application"]
OptionValue = str | int | bool


# --- Dữ liệu core đưa cho gói ---


@dataclass(frozen=True)
class PackContext:
    """Thông tin tiết dạy."""

    title: str
    grade_level: str = ""
    duration_minutes: int = 45
    objectives: tuple[str, ...] = ()
    language: str = "vi"
    lesson_type_id: str = ""
    options: Mapping[str, OptionValue] = field(default_factory=dict)


@dataclass(frozen=True)
class Chapter:
    """Một phần của dàn ý."""

    index: int  # từ 1
    title: str
    activity: str
    minutes: int
    objectives: tuple[str, ...] = ()


@dataclass(frozen=True)
class SourceText:
    """Nguyên văn tài liệu của một phần."""

    text: str
    section_ids: tuple[str, ...] = ()


# --- Kết quả gói trả về ---


@dataclass(frozen=True)
class PromptAddition:
    """Chữ thêm vào cuối lệnh cho AI, và lời nhắc cho giáo viên."""

    text: str = ""
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class Issue:
    """Một chỗ giáo viên cần xem lại. Gói không tự sửa nội dung."""

    message: str  # câu tiếng Việt hiện cho giáo viên
    index: int | None = None  # vị trí từ 0 trong danh sách core đưa; None là cả danh sách


class SubjectHooks:
    """Việc gói làm thêm quanh các bước của core. Gói kế thừa và chỉ viết hàm nó cần.

    Các hàm chạy đồng bộ, không gọi mạng. Lỗi hoặc quá giờ thì core bỏ qua kết quả.
    """

    def before_outline(self, ctx: PackContext, document_map: str) -> PromptAddition:
        return PromptAddition()

    def after_outline(self, ctx: PackContext, chapters: Sequence[Chapter]) -> list[Issue]:
        return []

    def chapter_prompt(
        self, ctx: PackContext, chapter: Chapter, source: SourceText
    ) -> PromptAddition:
        return PromptAddition()

    def after_chapter(
        self,
        ctx: PackContext,
        chapter: Chapter,
        slides: Sequence[SlideSpec],
        source: SourceText,
    ) -> list[Issue]:
        return []

    def after_deck(self, ctx: PackContext, deck: SlideDeckSpec) -> list[Issue]:
        return []

    def narration_prompt(self, ctx: PackContext, slide: SlideSpec) -> PromptAddition:
        return PromptAddition()

    def after_narration(self, ctx: PackContext, slide: SlideSpec, script: str) -> list[Issue]:
        return []


@dataclass(frozen=True)
class BlockModule:
    """Phần máy chủ của một khối slide. Phần vẽ nằm ở BlockModule bên TypeScript, cùng `type`."""

    type: str  # "<gói>.<khối>", ví dụ "literature.annotated_excerpt"
    model: type[ElementPart]
    outline: Callable[[Any], ElementOutline]  # dùng cho PowerPoint, HTML, PNG
    prompt_example: Mapping[str, Any]  # mẫu cho AI, phải hợp lệ theo `model`


# --- Bản khai của gói (manifest.json) ---


class _Strict(BaseModel):
    # Gõ sai tên trường thì báo lỗi, không lặng lẽ bỏ qua.
    model_config = ConfigDict(extra="forbid", frozen=True)


class Activity(_Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)
    label: str = Field(min_length=1, max_length=40)
    role: ActivityRole
    time_share: float = Field(gt=0.0, le=1.0)


class LessonType(_Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)
    label: str = Field(min_length=1, max_length=20)
    activities: tuple[Activity, ...] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def _activities_fill_the_lesson(self) -> Self:
        if len({a.id for a in self.activities}) != len(self.activities):
            raise ValueError("Mã hoạt động bị trùng.")
        if abs(sum(a.time_share for a in self.activities) - 1.0) > 0.001:
            raise ValueError("Tổng time_share phải bằng 1.")
        return self


class Choice(_Strict):
    value: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=30)


class PackOption(_Strict):
    """Một tùy chọn riêng của môn ở trang Tài liệu. Core tự vẽ theo `kind`."""

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)
    label: str = Field(min_length=1, max_length=40)
    kind: Literal["single", "toggle", "number"]
    choices: tuple[Choice, ...] = ()
    default: OptionValue | None = None  # number để trống nghĩa là tự động
    minimum: int | None = None
    maximum: int | None = None
    lesson_types: tuple[str, ...] = ()  # trống là mọi loại tiết

    def accepts(self, value: Any) -> bool:
        if self.kind == "toggle":
            return isinstance(value, bool)
        if self.kind == "single":
            return isinstance(value, str) and value in {c.value for c in self.choices}
        if not isinstance(value, int) or isinstance(value, bool):
            return False
        return (self.minimum is None or value >= self.minimum) and (
            self.maximum is None or value <= self.maximum
        )

    @model_validator(mode="after")
    def _kind_fits(self) -> Self:
        if self.kind == "single" and not 2 <= len(self.choices) <= 4:
            raise ValueError("Tùy chọn single cần từ 2 đến 4 lựa chọn.")
        if self.kind != "single" and self.choices:
            raise ValueError("Chỉ tùy chọn single mới có choices.")
        if self.default is None:
            if self.kind != "number":
                raise ValueError("Tùy chọn single và toggle phải có default.")
        elif not self.accepts(self.default):
            raise ValueError("default không hợp với kiểu của tùy chọn.")
        return self


class Requirement(_Strict):
    """Một mục nên có. Có mặt khi thấy một từ khóa bất kỳ hoặc đúng dấu hiệu `signal`."""

    label: str = Field(min_length=1, max_length=200)
    keywords: tuple[str, ...] = ()
    signal: Literal["formula", "code", "question", "image"] | None = None


class Teaching(_Strict):
    """Cách dạy của môn: core đưa vào lệnh cho AI và bước đối chiếu của mọi loại tiết.

    Tên khối, hình, bố cục, màu là chuỗi để hợp đồng không phụ thuộc phần vẽ; core kiểm tra khi nạp.
    """

    description: str = Field(min_length=1, max_length=200)
    framework: str = Field(min_length=1)
    competencies: tuple[str, ...] = Field(min_length=1)
    slide_rules: str = Field(min_length=1)
    style_guidelines: str = Field(min_length=1)
    critic_rubric: tuple[str, ...] = Field(min_length=1)
    preferred_layouts: tuple[str, ...] = Field(min_length=1)
    preferred_elements: tuple[str, ...] = ()
    figure_kinds: tuple[str, ...] = ()
    required_inputs: tuple[Requirement, ...] = ()
    required_outputs: tuple[Requirement, ...] = ()
    default_theme: str = "academic_dark"
    background_motif: str = "none"
    visual_style_prompt: str = ""


class SubjectManifest(_Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)
    name: str = Field(min_length=1, max_length=80)
    version: int = Field(ge=1)
    ports_version: int
    teaching: Teaching
    lesson_types: tuple[LessonType, ...] = Field(min_length=1, max_length=5)
    options: tuple[PackOption, ...] = ()

    def options_for(self, lesson_type_id: str) -> tuple[PackOption, ...]:
        return tuple(
            o for o in self.options if not o.lesson_types or lesson_type_id in o.lesson_types
        )

    @model_validator(mode="after")
    def _names_match(self) -> Self:
        lesson_ids = [t.id for t in self.lesson_types]
        if len(set(lesson_ids)) != len(lesson_ids):
            raise ValueError("Mã loại tiết bị trùng.")
        if len({o.id for o in self.options}) != len(self.options):
            raise ValueError("Mã tùy chọn bị trùng.")
        for option in self.options:
            if unknown := set(option.lesson_types) - set(lesson_ids):
                raise ValueError(f"Tùy chọn {option.id} trỏ tới loại tiết lạ: {sorted(unknown)}")
        for lesson_id in lesson_ids:
            if len(self.options_for(lesson_id)) > 3:
                raise ValueError(f"Loại tiết {lesson_id} có hơn 3 tùy chọn.")
        return self


@dataclass(frozen=True)
class SubjectModule:
    """Tất cả những gì một gói môn cắm vào core."""

    manifest: SubjectManifest
    hooks: SubjectHooks = field(default_factory=SubjectHooks)
    blocks: tuple[BlockModule, ...] = ()
