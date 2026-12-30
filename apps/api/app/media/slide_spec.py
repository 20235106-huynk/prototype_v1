import json
import logging
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any, Literal, Self, get_args
from uuid import uuid4

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainValidator,
    SerializeAsAny,
    StringConstraints,
    TypeAdapter,
    ValidationError,
    WithJsonSchema,
    model_validator,
)
from pydantic.json_schema import SkipJsonSchema

from app.media.figures import Figure

logger = logging.getLogger(__name__)

SlideThemeName = Literal[
    "academic_dark",
    "modern_light",
    "minimal_slate",
    "stem_blueprint",
]

SlideLayout = Literal[
    "title",
    "bullets",
    "two_column",
    "image_split",
    "visual_focus",
    "formula_walkthrough",
    "code_walkthrough",
    "summary",
]

BloomLevel = Literal[
    "remember",
    "understand",
    "apply",
    "analyze",
    "evaluate",
    "create",
]


# Nguồn của hình: lấy từ tài liệu, AI tạo, giáo viên tự thêm, hoặc vẽ từ thông số.
ImageSource = Literal["material", "ai", "teacher", "drawn"]

# Kết quả đối chiếu slide với tài liệu. needs_review gồm cả trường hợp bước kiểm tra bị lỗi.
# manual dùng cho slide do giáo viên tự thêm, không hiện cảnh báo AI chưa đối chiếu.
GroundingStatus = Literal["grounded", "needs_review", "manual"]


class ThemeTokens(BaseModel):
    name: SlideThemeName = "academic_dark"
    background_color: str = "#0F172A"
    surface_color: str = "#1E293B"
    primary_color: str = "#38BDF8"
    accent_color: str = "#818CF8"
    text_color: str = "#F8FAFC"
    muted_text_color: str = "#94A3B8"
    border_color: str = "rgba(148, 163, 184, 0.24)"
    code_background: str = "#020617"
    font_family: str = "Inter, 'DejaVu Sans', 'Noto Sans', system-ui, sans-serif"
    mono_font_family: str = "'JetBrains Mono', 'DejaVu Sans Mono', monospace"


BackgroundMotif = Literal[
    "none",
    "blueprint_grid",
    "terminal_dots",
    "editorial_lines",
    "clean_cards",
]


# --- Khối chuyên môn trong slide ----------------------------------------------------------------
# Bản TypeScript: packages/design-system/src/types/elements.ts. Tên trường và trường bắt buộc phải
# giống hệt (test_slide_elements.py so hai file). Cách ghi công thức: spec/04 mục 2.

# Hạ các giới hạn dưới đây thì khối đã lưu mà vượt mức sẽ mất khi mở lại bài (keep_valid_elements).
MAX_SLIDE_ELEMENTS = 6
DEFAULT_PAUSE_SEC: float = 0.6
MAX_PAUSE_SEC: float = 5.0

Label = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
Sentence = Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)]
Quote = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1200)]
Code = Annotated[str, Field(max_length=4000)]


class ElementPart(BaseModel):
    # AI hay ghi năm, số liệu thành số (1986) thay vì chữ.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    @model_validator(mode="before")
    @classmethod
    def _null_means_missing(cls, data: Any) -> Any:
        """AI hay ghi null cho ô trống: coi như không gửi, để không mất cả khối."""
        if isinstance(data, dict):
            return {key: value for key, value in data.items() if value is not None}
        return data


# Toán, Lý, Hóa, Kỹ thuật


class TheoremBoxElement(ElementPart):
    type: Literal["theorem_box"]
    kind: Literal["theorem", "definition", "corollary", "law", "lemma"]
    label: Label | None = None
    title: Label = Field(min_length=1)
    # Được để trống: định nghĩa thường không có giả thiết.
    hypothesis: Sentence
    conclusion: Sentence = Field(min_length=1)
    formula_latex: Sentence | None = None


class FormulaSymbol(ElementPart):
    symbol: Label = Field(min_length=1)
    meaning: Sentence = Field(min_length=1)
    unit: Label | None = None


class FormulaLegendElement(ElementPart):
    type: Literal["formula_legend"]
    formula_latex: Sentence = Field(min_length=1)
    caption: Sentence | None = None
    items: list[FormulaSymbol] = Field(min_length=1, max_length=8)


class DerivationStep(ElementPart):
    label: Label | None = None
    expression: Sentence = Field(min_length=1)
    note: Sentence | None = None
    is_latex: bool = False


class StepDerivationElement(ElementPart):
    type: Literal["step_derivation"]
    title: Label | None = None
    steps: list[DerivationStep] = Field(min_length=1, max_length=8)


class PitfallAlertElement(ElementPart):
    type: Literal["pitfall_alert"]
    title: Label = Field(min_length=1)
    mistake: Sentence = Field(min_length=1)
    fix: Sentence = Field(min_length=1)
    severity: Literal["warning", "danger"] = "warning"


# Công nghệ thông tin


class CodeSpotlightElement(ElementPart):
    type: Literal["code_spotlight"]
    code: Code = Field(min_length=1)
    language: str = Field(max_length=32)
    filename: Label | None = None
    highlight_lines: list[Annotated[int, Field(ge=1)]] = Field(default_factory=list, max_length=50)
    caption: Sentence | None = None


class IoTraceElement(ElementPart):
    type: Literal["io_trace"]
    title: Label | None = None
    input_label: Label | None = None
    # Được để trống: có chương trình không cần đầu vào hoặc không in gì.
    input: Code
    output_label: Label | None = None
    output: Code
    note: Sentence | None = None


class FlowNode(ElementPart):
    id: Label = Field(min_length=1)
    label: Label = Field(min_length=1)
    sublabel: Label | None = None


class FlowEdge(ElementPart):
    # "from" là từ khóa của Python nên phải đặt tên khác; JSON vẫn ghi là "from".
    model_config = ConfigDict(serialize_by_alias=True)

    source: Label = Field(alias="from", min_length=1)
    to: Label = Field(min_length=1)
    label: Label | None = None


class FlowDiagramElement(ElementPart):
    type: Literal["flow_diagram"]
    title: Label | None = None
    direction: Literal["horizontal", "vertical"] = "horizontal"
    nodes: list[FlowNode] = Field(min_length=3, max_length=5)
    edges: list[FlowEdge] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _edges_join_known_nodes(self) -> Self:
        ids = {node.id for node in self.nodes}
        if len(ids) < len(self.nodes):
            raise ValueError("Mỗi nút phải có id riêng.")
        if any(edge.source not in ids or edge.to not in ids for edge in self.edges):
            raise ValueError("Mũi tên phải nối hai nút có trong sơ đồ.")
        return self


class ComplexityChipsElement(ElementPart):
    type: Literal["complexity_chips"]
    time_complexity: Label = Field(min_length=1)
    space_complexity: Label = Field(min_length=1)
    pros: list[Sentence] = Field(max_length=6)
    tradeoffs: list[Sentence] = Field(max_length=6)


# Kinh tế, Xã hội, Pháp luật, Lịch sử


class StatCard(ElementPart):
    value: Label = Field(min_length=1)
    label: Label = Field(min_length=1)
    detail: Sentence | None = None
    source: Label | None = None


class StatCardsElement(ElementPart):
    type: Literal["stat_cards"]
    items: list[StatCard] = Field(min_length=2, max_length=3)


class Milestone(ElementPart):
    period: Label = Field(min_length=1)
    title: Label = Field(min_length=1)
    description: Sentence | None = None


class TimelineStripElement(ElementPart):
    type: Literal["timeline_strip"]
    title: Label | None = None
    milestones: list[Milestone] = Field(min_length=1, max_length=8)


class CauseEffectRow(ElementPart):
    left: Sentence = Field(min_length=1)
    right: Sentence = Field(min_length=1)


class CauseEffectMatrixElement(ElementPart):
    type: Literal["cause_effect_matrix"]
    mode: Literal["cause_effect", "contrast"] = "cause_effect"
    left_title: Label = Field(min_length=1)
    right_title: Label = Field(min_length=1)
    rows: list[CauseEffectRow] = Field(min_length=1, max_length=6)


class SourceQuoteElement(ElementPart):
    type: Literal["source_quote"]
    quote: Quote = Field(min_length=1)
    attribution: Label | None = None
    source_section_id: Label | None = None


# Ngoại ngữ


class VocabItem(ElementPart):
    term: Label = Field(min_length=1)
    part_of_speech: Label | None = None
    ipa: Label | None = None
    meaning: Sentence = Field(min_length=1)
    example: Sentence | None = None


class VocabCardElement(ElementPart):
    type: Literal["vocab_card"]
    items: list[VocabItem] = Field(min_length=1, max_length=8)


class GrammarSlot(ElementPart):
    text: Label = Field(min_length=1)
    role: Label | None = None
    highlight: bool = False


class GrammarPatternElement(ElementPart):
    type: Literal["grammar_pattern"]
    title: Label | None = None
    slots: list[GrammarSlot] = Field(min_length=1, max_length=8)
    example: Sentence | None = None
    note: Sentence | None = None


class DialogueTurn(ElementPart):
    speaker: Label = Field(min_length=1)
    # Không ghi thì để trống, nơi vẽ tự xếp bên theo người nói.
    side: Literal["left", "right"] | None = None
    text: Sentence = Field(min_length=1)
    translation: Sentence | None = None


class DialogueBubblesElement(ElementPart):
    type: Literal["dialogue_bubbles"]
    context: Sentence | None = None
    turns: list[DialogueTurn] = Field(min_length=1, max_length=8)


class ErrorCorrection(ElementPart):
    incorrect: Sentence = Field(min_length=1)
    correct: Sentence = Field(min_length=1)
    explanation: Sentence | None = None


class ErrorCorrectionPairElement(ElementPart):
    type: Literal["error_correction_pair"]
    title: Label | None = None
    pairs: list[ErrorCorrection] = Field(min_length=1, max_length=6)


# Dùng chung cho mọi môn


class Objective(ElementPart):
    text: Sentence = Field(min_length=1)
    bloom_level: BloomLevel | None = None


class ObjectiveListElement(ElementPart):
    type: Literal["objective_list"]
    title: Label | None = None
    items: list[Objective] = Field(min_length=1, max_length=8)


class KeyTakeawaysElement(ElementPart):
    type: Literal["key_takeaways"]
    title: Label | None = None
    items: list[Sentence] = Field(min_length=1, max_length=8)


class MiniQuizElement(ElementPart):
    type: Literal["mini_quiz"]
    question: Sentence = Field(min_length=1)
    options: list[Sentence] = Field(min_length=3, max_length=4)
    correct_index: int = Field(ge=0)
    explanation: Sentence | None = None

    @model_validator(mode="after")
    def _answer_is_an_option(self) -> Self:
        if self.correct_index >= len(self.options):
            raise ValueError("correct_index phải trỏ tới một đáp án trong options.")
        return self


MAX_UNKNOWN_ELEMENT_BYTES = 16 * 1024
_MAX_UNKNOWN_JSON_DEPTH = 32


def _has_pack_prefix(kind: str) -> bool:
    """Tên khối của gói có dạng '<gói>.<khối>', không chứa khoảng trắng."""
    prefix, sep, suffix = kind.partition(".")
    return bool(sep and prefix and suffix) and not any(ch.isspace() for ch in kind)


def _is_plain_json(value: Any, depth: int = 0) -> bool:
    if depth > _MAX_UNKNOWN_JSON_DEPTH:
        return False
    if value is None or isinstance(value, (bool, int, str)):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, list):
        return all(_is_plain_json(item, depth + 1) for item in value)
    if isinstance(value, dict):
        return all(
            isinstance(key, str) and _is_plain_json(item, depth + 1)
            for key, item in value.items()
        )
    return False


class UnknownElement(ElementPart):
    """Khối của gói môn đã bị rút: giữ nguyên dữ liệu để khi cắm lại gói không mất."""

    model_config = ConfigDict(extra="allow", coerce_numbers_to_str=False)

    type: str = Field(min_length=3, max_length=80)

    @model_validator(mode="before")
    @classmethod
    def _null_means_missing(cls, data: Any) -> Any:
        # Giữ nguyên cả giá trị null để không làm thay đổi dữ liệu đã lưu của gói bị rút.
        return data

    @model_validator(mode="after")
    def _valid_unknown_payload(self) -> Self:
        if not _has_pack_prefix(self.type):
            raise ValueError("Tên khối của gói phải có dạng '<gói>.<khối>'.")
        raw = self.model_dump()
        if not _is_plain_json(raw):
            raise ValueError("Khối của gói chỉ nhận dữ liệu JSON thuần.")
        encoded = json.dumps(raw, ensure_ascii=False, allow_nan=False).encode("utf-8")
        if len(encoded) > MAX_UNKNOWN_ELEMENT_BYTES:
            raise ValueError(f"Khối vượt quá giới hạn {MAX_UNKNOWN_ELEMENT_BYTES} byte JSON.")
        return self


BuiltinSlideElement = Annotated[
    TheoremBoxElement
    | FormulaLegendElement
    | StepDerivationElement
    | PitfallAlertElement
    | CodeSpotlightElement
    | IoTraceElement
    | FlowDiagramElement
    | ComplexityChipsElement
    | StatCardsElement
    | TimelineStripElement
    | CauseEffectMatrixElement
    | SourceQuoteElement
    | VocabCardElement
    | GrammarPatternElement
    | DialogueBubblesElement
    | ErrorCorrectionPairElement
    | ObjectiveListElement
    | KeyTakeawaysElement
    | MiniQuizElement,
    Field(discriminator="type"),
]

_BUILTIN_SLIDE_ELEMENT = TypeAdapter(BuiltinSlideElement)

# Tên 19 khối sẵn có ("theorem_box"...) → model.
SLIDE_ELEMENT_MODELS: dict[str, type[ElementPart]] = {
    get_args(model.model_fields["type"].annotation)[0]: model
    for model in get_args(get_args(BuiltinSlideElement)[0])
}


def _pack_blocks() -> Mapping[str, Any]:
    # Import trong hàm để tránh vòng lặp với app.ports.contract.
    from app.ports.registry import installed

    return installed().blocks


def all_element_types() -> set[str]:
    """Tên mọi khối hợp lệ: 19 khối sẵn có và các khối từ gói môn đang cắm."""
    return set(SLIDE_ELEMENT_MODELS) | set(_pack_blocks())


def validate_slide_element(item: Any) -> ElementPart:
    """Kiểm tra một khối: 19 khối sẵn có, khối của gói đang cắm, hoặc UnknownElement."""
    if isinstance(item, dict):
        kind = item.get("type")
        if kind in SLIDE_ELEMENT_MODELS:
            return _BUILTIN_SLIDE_ELEMENT.validate_python(item)
        if isinstance(kind, str):
            block = _pack_blocks().get(kind)
            if block is not None:
                return block.model.model_validate(item)
            if _has_pack_prefix(kind):
                return UnknownElement.model_validate(item)
        raise ValueError(f"Loại khối không hợp lệ: {kind!r}")

    if isinstance(item, ElementPart):
        kind = getattr(item, "type", None)
        if kind in SLIDE_ELEMENT_MODELS:
            return _BUILTIN_SLIDE_ELEMENT.validate_python(item)
        if isinstance(kind, str):
            block = _pack_blocks().get(kind)
            if block is not None:
                if isinstance(item, block.model):
                    return item
                return block.model.model_validate(item.model_dump(mode="json"))
            if isinstance(item, UnknownElement):
                return UnknownElement.model_validate(item.model_dump())
            if _has_pack_prefix(kind):
                return UnknownElement.model_validate(item.model_dump(mode="json"))
        raise ValueError(f"Loại khối không hợp lệ: {kind!r}")

    raise ValueError("Khối slide phải là đối tượng JSON.")


SlideElement = Annotated[
    # SerializeAsAny: lưu đủ trường của từng loại khối, không chỉ các trường của ElementPart.
    SerializeAsAny[ElementPart],
    PlainValidator(validate_slide_element),
    WithJsonSchema({"type": "object", "additionalProperties": True}),
]


def keep_valid_elements(raw: Any) -> list[ElementPart]:
    """Bỏ riêng khối sai hoặc lạ, để một khối hỏng không làm mất cả bộ slide đã trả tiền."""
    kept: list[ElementPart] = []
    for item in raw if isinstance(raw, list) else []:
        try:
            kept.append(validate_slide_element(item))
        except (ValidationError, ValueError) as error:
            detail: Any = (
                error.errors(include_input=False)
                if isinstance(error, ValidationError)
                else str(error)
            )
            logger.warning("Dropped a bad slide element: %s", detail)
    if len(kept) > MAX_SLIDE_ELEMENTS:
        logger.warning("Dropped %s extra slide elements", len(kept) - MAX_SLIDE_ELEMENTS)
    return kept[:MAX_SLIDE_ELEMENTS]


class Caption(BaseModel):
    text: str
    start: float
    end: float


class SlideSpec(BaseModel):
    # Mã cố định, sắp xếp lại không đổi. Hình, âm thanh và so sánh cũ/mới dựa vào mã này.
    slide_id: str = Field(default_factory=lambda: str(uuid4()), max_length=64)
    slide_number: int = Field(ge=1)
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
    # image_prompt là lời nhắc cho model vẽ. image_hint là gợi ý hiện ở khung chờ hình,
    # viết bằng ngôn ngữ của bài.
    image_prompt: str | None = None
    image_hint: str | None = None
    # Lưu trong database là image_key, audio_key. Máy chủ điền image_url, audio_url khi trả về.
    image_key: str | None = None
    image_source: ImageSource | None = None
    visual_element_id: str | None = None
    # Thông số của hình khoa học (image_source = "drawn"). Ẩn khỏi JSON schema vì union rất dài;
    # prompt soạn slide tự mô tả các loại gói môn cho phép.
    figure: SkipJsonSchema[Figure | None] = None
    image_url: str | None = None
    audio_key: str | None = None
    audio_hash: str | None = None
    # Số lần giáo viên cho đọc lại từng câu mà không đổi chữ: dấu vết của câu → số lần.
    # Máy chủ giữ, web không gửi lên.
    voice_takes: SkipJsonSchema[dict[str, int]] = Field(default_factory=dict)
    audio_url: str | None = None
    speaker_notes: str = ""
    # Lời đọc cho video. Để trống cho tới lần chạy "narration".
    narration_script: str = ""
    # Dấu vết của slide lúc viết lời đọc (narration_source_hash trong lectures/source.py).
    narration_source_hash: str | None = None
    narration_edited: bool = False  # giáo viên đã sửa tay, AI không được tự ghi đè
    # Mốc phụ đề theo từng câu, chỉ gắn lúc dựng video; ẩn khỏi JSON schema của LLM.
    captions: SkipJsonSchema[list[Caption] | None] = None
    # Ba thông tin độ tin cậy tách nhau, để cái này không che cái kia.
    # Mặc định needs_review: chưa kiểm tra thì không được coi là đạt.
    grounding_status: GroundingStatus = "needs_review"
    grounding_issues: list[str] = Field(default_factory=list)
    teacher_edited: bool = False
    teacher_reviewed: bool = False  # chỉ nút "Tôi đã kiểm tra" đặt được
    source_section_ids: list[str] = Field(default_factory=list)
    source_citations: list[str] = Field(default_factory=list)
    # Bản lưu trước của riêng slide này (cho slide_rewrite), ẩn khỏi JSON schema của LLM.
    previous_slide: SkipJsonSchema[dict[str, Any] | None] = None
    # Khoảng nghỉ riêng sau lời đọc (giây, 0..5); None dùng DEFAULT_PAUSE_SEC.
    pause_after_sec: SkipJsonSchema[float | None] = Field(
        default=None, ge=0.0, le=MAX_PAUSE_SEC, allow_inf_nan=False
    )
    # Ẩn slide khỏi video (vẫn giữ khi trình chiếu và xuất PowerPoint).
    hidden_from_video: SkipJsonSchema[bool] = False
    # Khối chuyên môn trong vùng nội dung; trống thì vẽ theo bullets, cột, công thức.
    elements: Annotated[list[SlideElement], BeforeValidator(keep_valid_elements)] = Field(
        default_factory=list
    )
    estimated_duration_sec: float = Field(default=8.0, ge=2.0, le=180.0)


class SlideDeckSpec(BaseModel):
    deck_title: str = Field(min_length=1, max_length=200)
    subject_pack: str = "general"
    pedagogical_framework: str = "Bloom's Taxonomy"
    target_audience: str = "Sinh viên / Người học"
    learning_objectives: list[str] = Field(default_factory=list)
    background_motif: BackgroundMotif = "none"  # theo gói môn lúc soạn
    theme: ThemeTokens = Field(default_factory=ThemeTokens)
    # Không giới hạn ở đây: hạ MAX_DECK_SLIDES không được làm bài đã lưu mở không nổi.
    slides: list[SlideSpec] = Field(min_length=1)
    # Hash dàn ý đã dùng để soạn, để khôi phục bộ trước thì slides_source_hash cũng về đúng.
    outline_hash: SkipJsonSchema[str | None] = None


def effective_pause_sec(slide: SlideSpec) -> float:
    """Khoảng nghỉ sau lời đọc của slide; None dùng mặc định DEFAULT_PAUSE_SEC."""
    return DEFAULT_PAUSE_SEC if slide.pause_after_sec is None else slide.pause_after_sec


def video_slides(deck: SlideDeckSpec) -> list[SlideSpec]:
    """Các slide được đưa vào video (bỏ qua slide có hidden_from_video=True)."""
    return [slide for slide in deck.slides if not slide.hidden_from_video]


# Bố cục không vẽ khối chuyên môn; phải khớp với `shownElements` ở `element-fit.ts`.
_HIDDEN_ELEMENT_LAYOUTS = frozenset({"title", "two_column", "visual_focus"})


def visible_elements(slide: SlideSpec) -> list[SlideElement]:
    """Các khối chuyên môn thật sự được vẽ trên slide (mọi loại hợp lệ; khớp shownElements ở TS)."""
    if slide.layout in _HIDDEN_ELEMENT_LAYOUTS or not slide.elements:
        return []
    return list(slide.elements)


def _element_text_parts(element: SlideElement) -> list[str | None]:
    if isinstance(element, TheoremBoxElement):
        return [
            element.label,
            element.title,
            element.hypothesis,
            element.conclusion,
            element.formula_latex,
        ]
    if isinstance(element, FormulaLegendElement):
        parts: list[str | None] = [element.formula_latex, element.caption]
        for item in element.items:
            parts.extend([item.symbol, item.meaning, item.unit])
        return parts
    if isinstance(element, StepDerivationElement):
        parts = [element.title]
        for step in element.steps:
            parts.extend([step.label, step.expression, step.note])
        return parts
    if isinstance(element, PitfallAlertElement):
        return [element.title, element.mistake, element.fix]
    if isinstance(element, CodeSpotlightElement):
        return [element.filename, element.language, element.code, element.caption]
    if isinstance(element, IoTraceElement):
        return [
            element.title,
            element.input_label,
            element.input,
            element.output_label,
            element.output,
            element.note,
        ]
    if isinstance(element, FlowDiagramElement):
        parts = [element.title]
        for node in element.nodes:
            parts.extend([node.label, node.sublabel])
        for edge in element.edges:
            parts.append(edge.label)
        return parts
    if isinstance(element, ComplexityChipsElement):
        return [
            element.time_complexity,
            element.space_complexity,
            *element.pros,
            *element.tradeoffs,
        ]
    if isinstance(element, StatCardsElement):
        parts = []
        for item in element.items:
            parts.extend([item.value, item.label, item.detail])
        return parts
    if isinstance(element, TimelineStripElement):
        parts = [element.title]
        for milestone in element.milestones:
            parts.extend([milestone.period, milestone.title, milestone.description])
        return parts
    if isinstance(element, CauseEffectMatrixElement):
        parts = [element.left_title, element.right_title]
        for row in element.rows:
            parts.extend([row.left, row.right])
        return parts
    if isinstance(element, SourceQuoteElement):
        return [element.quote, element.attribution]
    if isinstance(element, VocabCardElement):
        parts = []
        for item in element.items:
            parts.extend([item.term, item.part_of_speech, item.ipa, item.meaning, item.example])
        return parts
    if isinstance(element, GrammarPatternElement):
        parts = [element.title]
        for slot in element.slots:
            parts.extend([slot.text, slot.role])
        parts.extend([element.example, element.note])
        return parts
    if isinstance(element, DialogueBubblesElement):
        parts = [element.context]
        for turn in element.turns:
            parts.extend([turn.speaker, turn.text, turn.translation])
        return parts
    if isinstance(element, ErrorCorrectionPairElement):
        parts = [element.title]
        for pair in element.pairs:
            parts.extend([pair.incorrect, pair.correct, pair.explanation])
        return parts
    if isinstance(element, ObjectiveListElement):
        return [element.title, *(item.text for item in element.items)]
    if isinstance(element, KeyTakeawaysElement):
        return [element.title, *element.items]
    if isinstance(element, MiniQuizElement):
        answer_letter = chr(65 + element.correct_index)
        return [
            element.question,
            *element.options,
            f"Đáp án: {answer_letter}",
            element.explanation,
        ]
    # Khối của gói môn hoặc gói đã rút: lấy chữ từ outline.
    from app.media.element_outline import outline_element

    outline = outline_element(element)
    parts = [outline.title]
    for line in (*outline.lines, *outline.answer):
        parts.extend([line.label, line.text])
    return parts


def visible_text(slide: SlideSpec) -> str:
    """Chữ người học nhìn thấy trên slide, mỗi ô một dòng (không gồm ghi chú, lời đọc)."""
    parts: list[str | None] = [
        slide.title,
        slide.subtitle,
        *slide.bullets,
        *slide.left_column,
        *slide.right_column,
        slide.formula_latex,
        slide.code_block,
        slide.callout,
    ]
    for element in visible_elements(slide):
        parts.extend(_element_text_parts(element))
    return "\n".join(part for part in parts if part)


# Fallback copy of packages/design-system/src/tokens/themes.json so the API container
# still works when built outside the monorepo root.
_FALLBACK_THEMES: dict[str, dict[str, Any]] = {
    "academic_dark": {
        "name": "academic_dark",
        "background_color": "#0F172A",
        "surface_color": "#1E293B",
        "primary_color": "#38BDF8",
        "accent_color": "#818CF8",
        "text_color": "#F8FAFC",
        "muted_text_color": "#94A3B8",
        "border_color": "rgba(148, 163, 184, 0.24)",
        "code_background": "#020617",
    },
    "modern_light": {
        "name": "modern_light",
        "background_color": "#F8FAFC",
        "surface_color": "#FFFFFF",
        "primary_color": "#0F4C81",
        "accent_color": "#0284C7",
        "text_color": "#0F172A",
        "muted_text_color": "#475569",
        "border_color": "rgba(15, 23, 42, 0.14)",
        "code_background": "#0F172A",
    },
    "minimal_slate": {
        "name": "minimal_slate",
        "background_color": "#F1F5F9",
        "surface_color": "#FFFFFF",
        "primary_color": "#334155",
        "accent_color": "#0D9488",
        "text_color": "#0F172A",
        "muted_text_color": "#64748B",
        "border_color": "rgba(51, 65, 85, 0.16)",
        "code_background": "#1E293B",
    },
    "stem_blueprint": {
        "name": "stem_blueprint",
        "background_color": "#0B132B",
        "surface_color": "#1C2541",
        "primary_color": "#5BC0BE",
        "accent_color": "#6FFFE9",
        "text_color": "#F8FAFC",
        "muted_text_color": "#94A3B8",
        "border_color": "rgba(91, 192, 190, 0.28)",
        "code_background": "#060B19",
    },
}


def _find_shared_themes(start: Path) -> Path | None:
    """Tìm themes.json từ các thư mục cha. Trong container không có file này nên trả None."""
    for folder in start.parents:
        candidate = folder / "packages" / "design-system" / "src" / "tokens" / "themes.json"
        if candidate.exists():
            return candidate
    return None


def _load_theme_presets(start: Path = Path(__file__)) -> dict[SlideThemeName, ThemeTokens]:
    raw = dict(_FALLBACK_THEMES)
    shared_json = _find_shared_themes(start.resolve())
    if shared_json:
        try:
            parsed = json.loads(shared_json.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                raw.update(parsed)
        except Exception:
            pass

    return {
        key: ThemeTokens.model_validate(raw.get(key, _FALLBACK_THEMES["academic_dark"]))
        for key in ("academic_dark", "modern_light", "minimal_slate", "stem_blueprint")
    }


THEME_PRESETS: dict[SlideThemeName, ThemeTokens] = _load_theme_presets()


def resolve_theme(
    theme_name: str | None = None,
    fallback: ThemeTokens | None = None,
) -> ThemeTokens:
    if theme_name and theme_name in THEME_PRESETS:
        return THEME_PRESETS[theme_name].model_copy(deep=True)  # type: ignore[index]
    if fallback is not None:
        return fallback.model_copy(deep=True)
    return THEME_PRESETS["academic_dark"].model_copy(deep=True)
