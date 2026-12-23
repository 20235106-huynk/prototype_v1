import json
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

from app.media.figures import Figure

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


# TODO(PR-DS-02): Khai báo 19 kiểu SlideElement, gộp thành union phân biệt bằng trường "type".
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
    # Thông số của hình khoa học (image_source = "drawn"). Ẩn khỏi JSON schema vì union rất dài;
    # prompt soạn slide tự mô tả các loại gói môn cho phép.
    figure: SkipJsonSchema[Figure | None] = None
    image_url: str | None = None
    audio_key: str | None = None
    # TODO(PR-PIPE-05): Dùng audio_hash để biết âm thanh cũ còn dùng lại được không.
    audio_hash: str | None = None
    audio_url: str | None = None
    speaker_notes: str = ""
    # Lời đọc cho video. Để trống cho tới lần chạy "narration".
    narration_script: str = ""
    # TODO(PR-FLOW-06): Tính narration_source_hash từ chữ nhìn thấy trên slide lúc viết lời đọc
    # (không tính ghi chú, hình, màu, số thứ tự).
    narration_source_hash: str | None = None
    narration_edited: bool = False  # giáo viên đã sửa tay, AI không được tự ghi đè
    # TODO(PR-AI-04): Thêm captions (danh sách {text, start, end}, không bắt buộc) cho phụ đề.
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
    # TODO(PR-DS-02): Thêm elements: list[SlideElement], mặc định rỗng để JSON cũ vẫn đọc được.
    estimated_duration_sec: float = Field(default=8.0, ge=2.0, le=180.0)


class SlideDeckSpec(BaseModel):
    deck_title: str = Field(min_length=1, max_length=200)
    subject_pack: str = "general"
    pedagogical_framework: str = "Bloom's Taxonomy"
    target_audience: str = "Sinh viên / Người học"
    learning_objectives: list[str] = Field(default_factory=list)
    # TODO(PR-DS-02): Thêm background_motif (mặc định "none"), LectureComposer gán theo gói môn.
    theme: ThemeTokens = Field(default_factory=ThemeTokens)
    # Không giới hạn ở đây: hạ MAX_DECK_SLIDES không được làm bài đã lưu mở không nổi.
    slides: list[SlideSpec] = Field(min_length=1)
    # Hash dàn ý đã dùng để soạn, để khôi phục bộ trước thì slides_source_hash cũng về đúng.
    outline_hash: SkipJsonSchema[str | None] = None


def visible_text(slide: SlideSpec) -> str:
    """Chữ người học nhìn thấy trên slide, mỗi ô một dòng (không gồm ghi chú, lời đọc)."""
    parts = [
        slide.title,
        slide.subtitle,
        *slide.bullets,
        *slide.left_column,
        *slide.right_column,
        slide.formula_latex,
        slide.code_block,
        slide.callout,
    ]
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
