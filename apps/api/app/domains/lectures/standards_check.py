"""Tiêu chuẩn đầu vào, đầu ra theo gói môn học. Chỉ báo chỗ thiếu, không chặn.

Mặc định của 7 gói nằm ở standards/defaults.json (khớp bảng spec/05 mục 3.3).
"""

import re
import unicodedata
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from app.media.element_outline import outline_element
from app.media.figures import FigureKind
from app.media.slide_spec import (
    SLIDE_ELEMENT_MODELS,
    CodeSpotlightElement,
    FormulaLegendElement,
    IoTraceElement,
    KeyTakeawaysElement,
    MiniQuizElement,
    ObjectiveListElement,
    PitfallAlertElement,
    SlideDeckSpec,
    SlideElement,
    SlideSpec,
    StepDerivationElement,
    TheoremBoxElement,
    visible_elements,
    visible_text,
)

AI_QUESTION_ISSUE = "Câu hỏi do AI đặt, không có trong tài liệu"

SLIDE_NUMBER_ISSUE = "Có câu dẫn theo số slide, số này có thể không còn đúng"
_SLIDE_NUMBER = re.compile(r"\b(?:slide|trang chiếu)\s+(?:số\s+|thứ\s+)?\d+", re.I)

Signal = Literal["formula", "code", "question", "image"]


class LessonActivity(BaseModel):
    """Một hoạt động trong tiết dạy, ví dụ mở đầu hoặc luyện tập."""

    activity: Literal["opening", "knowledge", "practice", "application"]
    label: str = Field(default="", max_length=80)  # tên hiển thị
    time_share: float = Field(ge=0.0, le=1.0, description="Phần thời gian của tiết, từ 0 đến 1")


class Requirement(BaseModel):
    """Một mục cần có. Có mặt khi thấy một từ khóa bất kỳ hoặc đúng dấu hiệu `signal`."""

    # Cấm trường lạ để gõ sai tên trong file dữ liệu thì báo lỗi, không bị lặng lẽ bỏ qua.
    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=200)
    keywords: list[str] = Field(default_factory=list, max_length=30)
    signal: Signal | None = None

    @model_validator(mode="before")
    @classmethod
    def _from_text(cls, value: Any) -> Any:
        return {"label": value} if isinstance(value, str) else value


class SubjectStandards(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lesson_structure: list[LessonActivity] = Field(default_factory=list, max_length=12)
    required_inputs: list[Requirement] = Field(default_factory=list, max_length=20)
    required_outputs: list[Requirement] = Field(default_factory=list, max_length=20)
    # Loại hình khoa học môn này được vẽ. Để trống thì không vẽ.
    figure_kinds: list[FigureKind] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_time_share(self) -> Self:
        if sum(a.time_share for a in self.lesson_structure) > 1.01:
            raise ValueError("Tổng thời gian các hoạt động vượt quá cả tiết.")
        return self


def load_default_standards(
    path: Path = Path(__file__).parent / "standards" / "defaults.json",
) -> dict[str, SubjectStandards]:
    adapter = TypeAdapter(dict[str, SubjectStandards])
    return adapter.validate_json(path.read_text(encoding="utf-8"))


def choose_lesson_structure(
    curriculum_structure: list[LessonActivity] | None,
    pack_standards: SubjectStandards | None,
    general_standards: SubjectStandards,
) -> list[LessonActivity]:
    """Lấy khung tiết của chương trình nếu có, rồi tới gói môn, cuối cùng là gói general."""
    return (
        curriculum_structure
        or (pack_standards.lesson_structure if pack_standards else None)
        or general_standards.lesson_structure
    )


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _has_phrase(text: str, phrase: str) -> bool:
    """Khớp trọn từ trên chữ đã chuẩn hóa, giữ nguyên dấu tiếng Việt."""
    phrase = _normalize(phrase)
    return bool(phrase) and re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text) is not None


def _keywords(item: Requirement) -> list[str]:
    return item.keywords or re.split(r"[,/]| hoặc ", item.label)


def _missing(items: list[Requirement], text: str, signals: set[Signal]) -> list[str]:
    text = _normalize(text)
    return [
        item.label
        for item in items
        if item.signal not in signals and not any(_has_phrase(text, k) for k in _keywords(item))
    ]


# Tên biến chỉ gồm một chữ (F, v0) hoặc vài chữ hoa (AB), để "giá trị = ..." không thành công thức.
_FORMULA = re.compile(
    r"\$[^$\n]+\$|\\frac|(?<![\w?&])(?:[A-Za-zΔα-ω]|[A-Z]{2,3})[_0-9]{0,2}[ \t]*=[ \t]*[^\s=]"
)
# Chỉ nhận dòng chắc chắn là code, để văn xuôi tiếng Việt hay tiếng Anh không bị tính nhầm.
_CODE = re.compile(
    r"```|^\s*(def \w+\(|#include\b|from [\w.]+ import |import [\w.]+\s*$|function \w+\("
    r"|for \w+ in .+:\s*$|SELECT .+ FROM )|\)\s*;\s*$",
    re.MULTILINE,
)


def find_missing_inputs(standards: SubjectStandards, material_text: str) -> list[str]:
    """Sau khi đọc tài liệu: trả danh sách thứ tài liệu nên có mà đang thiếu."""
    # Chữ trích ra không cho biết tài liệu có hình hay không, nên không có dấu hiệu "image".
    signals: set[Signal] = set()
    if _FORMULA.search(material_text):
        signals.add("formula")
    if _CODE.search(material_text):
        signals.add("code")
    if "?" in material_text:
        signals.add("question")
    return _missing(standards.required_inputs, material_text, signals)


# Công thức nội tuyến $...$ theo quy ước spec/04 mục 2 (giá tiền "$5" không khớp).
_INLINE_MATH = re.compile(r"(?<!\\)\$(?!\s)([^$\n]*?[^\s\\])\$(?!\d)")


def _element_has_formula(element: SlideElement) -> bool:
    if isinstance(element, FormulaLegendElement):
        return bool(element.formula_latex)
    if isinstance(element, TheoremBoxElement):
        if element.formula_latex:
            return True
        texts: list[str | None] = [element.hypothesis, element.conclusion]
    elif isinstance(element, StepDerivationElement):
        if any(step.is_latex for step in element.steps):
            return True
        texts = [t for step in element.steps for t in (step.expression, step.note)]
    elif isinstance(element, PitfallAlertElement):
        texts = [element.mistake, element.fix]
    elif isinstance(element, ObjectiveListElement):
        texts = [item.text for item in element.items]
    elif isinstance(element, KeyTakeawaysElement):
        texts = list(element.items)
    elif isinstance(element, MiniQuizElement):
        texts = [element.question, *element.options, element.explanation]
    elif getattr(element, "type", None) not in SLIDE_ELEMENT_MODELS:
        outline = outline_element(element)
        return any(
            line.kind == "formula" or (line.inline_math and bool(_INLINE_MATH.search(line.text)))
            for line in (*outline.lines, *outline.answer)
        )
    else:
        return False
    return any(bool(t and _INLINE_MATH.search(t)) for t in texts)


def _element_has_code(element: SlideElement) -> bool:
    if isinstance(element, CodeSpotlightElement):
        return True
    if getattr(element, "type", None) in SLIDE_ELEMENT_MODELS:
        return False
    outline = outline_element(element)
    return any(line.kind == "code" for line in (*outline.lines, *outline.answer))


def find_missing_outputs(standards: SubjectStandards, deck: SlideDeckSpec) -> list[str]:
    """Sau khi soạn: trả danh sách thứ bộ slide phải có mà đang thiếu."""
    text = "\n".join(visible_text(slide) for slide in deck.slides)
    shown = [element for slide in deck.slides for element in visible_elements(slide)]
    signals: set[Signal] = set()
    if any(s.formula_latex for s in deck.slides) or any(_element_has_formula(e) for e in shown):
        signals.add("formula")
    if any(s.code_block for s in deck.slides) or any(_element_has_code(e) for e in shown):
        signals.add("code")
    if "?" in text or any(isinstance(e, MiniQuizElement) for e in shown):
        signals.add("question")
    if any(s.image_key or s.figure or s.image_prompt for s in deck.slides):
        signals.add("image")
    return _missing(standards.required_outputs, text, signals)


def _strip_punctuation(text: str) -> str:
    cleaned = "".join(" " if unicodedata.category(c).startswith("P") else c for c in text)
    return _normalize(cleaned)


def _questions(slide: SlideSpec) -> list[str]:
    """Các câu hỏi trong chữ trên slide, đã bỏ dấu câu và nhãn kiểu "Câu hỏi 1:"."""
    # "?" trong code và công thức không phải câu hỏi.
    non_code_elements = [
        e for e in slide.elements if not isinstance(e, (CodeSpotlightElement, IoTraceElement))
    ]
    text = visible_text(
        slide.model_copy(
            update={"code_block": None, "formula_latex": None, "elements": non_code_elements}
        )
    )
    questions = []
    for sentence in re.split(r"(?<=[.!?…])\s+|\n", text):
        sentence = sentence.rstrip(" \"'”’»)]")
        if sentence.endswith("?"):
            label = r"^\s*(câu hỏi|câu|hỏi|thảo luận|vận dụng)[\s\d]*:"
            sentence = re.sub(label, "", unicodedata.normalize("NFC", sentence), flags=re.I)
            questions.append(_strip_punctuation(sentence))
    return [q for q in questions if q]


def mark_slide_numbers(slides: list[SlideSpec], source_text: str) -> None:
    """AI ghi "xem slide 4" lúc chưa biết số cuối cùng: báo để giáo viên sửa, không đoán số mới."""
    source = _normalize(source_text)
    for slide in slides:
        # Tiêu đề kiểu "Slide 1" là tên slide, không phải câu dẫn.
        text = f"{visible_text(slide.model_copy(update={'title': ''}))}\n{slide.speaker_notes}"
        if any(_normalize(found) not in source for found in _SLIDE_NUMBER.findall(text)):
            slide.grounding_status = "needs_review"
            if SLIDE_NUMBER_ISSUE not in slide.grounding_issues:
                slide.grounding_issues.append(SLIDE_NUMBER_ISSUE)


def mark_ai_questions(slides: list[SlideSpec], source_text: str) -> None:
    """Câu hỏi không có trong tài liệu nguồn thì đánh dấu slide cần giáo viên xem lại."""
    source = f" {_strip_punctuation(source_text)} "
    for slide in slides:
        if any(f" {question} " not in source for question in _questions(slide)):
            slide.grounding_status = "needs_review"
            if AI_QUESTION_ISSUE not in slide.grounding_issues:
                slide.grounding_issues.append(AI_QUESTION_ISSUE)
