import json
from typing import get_args

from openai import AsyncOpenAI
from pydantic import ValidationError

from app.core.config import settings
from app.core.llm_json import extract_json
from app.domains.lectures.element_prompt import ELEMENT_DESCRIPTIONS
from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS
from app.domains.lectures.schemas import GeneratePackDraftRequest, SubjectPackDraft
from app.domains.lectures.standards_check import SubjectStandards
from app.media.slide_spec import (
    BackgroundMotif,
    SlideLayout,
    SlideThemeName,
    all_element_types,
)

VALID_LAYOUTS: tuple[SlideLayout, ...] = (
    "title",
    "bullets",
    "two_column",
    "image_split",
    "visual_focus",
    "formula_walkthrough",
    "code_walkthrough",
    "summary",
)


def _available_element_descriptions() -> dict[str, str]:
    """Mô tả các khối sẵn có kèm khối từ gói môn đang cắm."""
    from app.ports.registry import installed

    descriptions = dict(ELEMENT_DESCRIPTIONS)
    for name, block in installed().blocks.items():
        if name not in descriptions:
            doc = (block.model.__doc__ or "").strip().splitlines()
            descriptions[name] = doc[0] if doc else "khối chuyên môn của gói môn"
    return descriptions


class PackAssistantService:
    """Uses the self-hosted LLM to draft a SubjectPack from a short user prompt."""

    def __init__(self) -> None:
        self._client = AsyncOpenAI(
            base_url=settings.LLM_BASE_URL,
            api_key=settings.effective_llm_api_key,
            timeout=120.0,
        )

    async def generate_draft(self, req: GeneratePackDraftRequest) -> SubjectPackDraft:
        if settings.LLM_MOCK_MODE:
            return self._build_mock_draft(req)

        schema_str = json.dumps(SubjectPackDraft.model_json_schema(), ensure_ascii=False)
        element_list = "\n".join(
            f"  * {name}: {desc}" for name, desc in _available_element_descriptions().items()
        )
        system_prompt = (
            "Bạn là chuyên gia thiết kế chương trình giảng dạy. Dựa trên tên môn học, đối tượng "
            "người học và mong muốn của giáo viên, hãy thiết kế một Gói cấu hình môn học (SubjectPack) "
            "hoàn chỉnh để hướng dẫn AI soạn slide và video bài giảng.\n"
            "Lưu ý bắt buộc:\n"
            f"- `preferred_layouts` chỉ chọn từ danh sách: {', '.join(VALID_LAYOUTS)} (nên có 'title' và 'summary').\n"
            "- `default_theme_name` chọn 1 trong 4 giá trị phù hợp nhất với môn học: "
            "'academic_dark' (CNTT/đại cương), 'stem_blueprint' (Toán/Kỹ thuật), "
            "'modern_light' (Y dược/Kinh tế/Luật/Lịch sử), 'minimal_slate' (Ngôn ngữ/Nhân văn).\n"
            "- `preferred_elements` chọn 3–6 loại khối phù hợp nhất với môn học từ danh sách:\n"
            f"{element_list}\n"
            "- `background_motif` chọn 1 trong 5 giá trị: 'none' (trung tính), "
            "'blueprint_grid' (Toán/Kỹ thuật), 'terminal_dots' (CNTT/Lập trình), "
            "'editorial_lines' (Văn/Sử/Kinh tế/Luật), 'clean_cards' (Ngoại ngữ).\n"
            "- `visual_style_prompt` viết bằng tiếng Anh, một câu ngắn mô tả phong cách vẽ hình "
            "minh họa của môn học và không yêu cầu chữ trong hình (luôn có 'no text').\n"
            "- `critic_rubric` phải có ít nhất 1 tiêu chí bắt buộc kiểm tra bám sát tài liệu gốc, không tự bịa số liệu/kiến thức.\n"
            "- `standards`: `lesson_structure` là khung một tiết dạy (tổng `time_share` bằng 1), "
            "`required_inputs` là thứ tài liệu nên có, `required_outputs` là thứ bộ slide phải "
            "có. Không tự đặt chương trình học cụ thể (tên bài, số tiết, yêu cầu cần đạt).\n"
            f"- Viết bằng ngôn ngữ '{req.language}'. Chỉ xuất JSON hợp lệ theo schema:\n{schema_str}"
        )
        user_prompt = (
            f"Tên / lĩnh vực môn học: {req.subject_name}\n"
            f"Đối tượng người học: {req.target_audience}\n"
            f"Gợi ý / yêu cầu cách dạy từ giáo viên: {req.teaching_notes or '(Tự đề xuất khung tối ưu cho môn này)'}"
        )

        resp = await self._client.chat.completions.create(
            model=settings.LLM_MODEL,
            **settings.llm_request_options,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            response_format={"type": "json_object"},
        )
        raw = extract_json(resp.choices[0].message.content or "{}")
        return self._parse_draft(raw)

    @staticmethod
    def _parse_draft(raw: str) -> SubjectPackDraft:
        data = json.loads(raw)
        if isinstance(data.get("preferred_elements"), list):
            allowed = all_element_types()
            # Bỏ tên khối lạ hoặc trùng để không làm hỏng bản nháp của AI.
            data["preferred_elements"] = list(
                dict.fromkeys(
                    name
                    for name in data["preferred_elements"]
                    if isinstance(name, str) and name in allowed
                )
            )
        elif "preferred_elements" in data:
            data["preferred_elements"] = []
        if "background_motif" in data and data["background_motif"] not in get_args(BackgroundMotif):
            data["background_motif"] = "none"
        if isinstance(data.get("visual_style_prompt"), str):
            data["visual_style_prompt"] = data["visual_style_prompt"].strip()[:1000]
        elif "visual_style_prompt" in data:
            data["visual_style_prompt"] = ""
        try:
            SubjectStandards.model_validate(data.get("standards") or {})
        except ValidationError:
            # Tiêu chuẩn sai cấu trúc thì bỏ riêng phần đó, giáo viên vẫn nhận được bản nháp.
            data.pop("standards")
        return SubjectPackDraft.model_validate(data)

    @staticmethod
    def _build_mock_draft(req: GeneratePackDraftRequest) -> SubjectPackDraft:
        lower = f"{req.subject_name} {req.teaching_notes}".lower()

        theme: SlideThemeName = "modern_light"
        layouts: list[SlideLayout] = ["title", "bullets", "two_column", "image_split", "summary"]
        framework = "Học qua tình huống & Phân tích thực tiễn (Case-Based Learning)"
        preferred_elements: list[str] = ["objective_list", "key_takeaways", "mini_quiz"]
        background_motif: BackgroundMotif = "none"
        visual_style_prompt = (
            "clean educational vector illustration, balanced academic palette, "
            "isolated subject on plain background, no text"
        )

        if any(k in lower for k in ("toán", "lý", "hóa", "cơ học", "điện", "thống kê", "công thức")):
            pack = BUILTIN_SUBJECT_PACKS["stem_math_physics"]
            theme = "stem_blueprint"
            layouts = ["title", "formula_walkthrough", "image_split", "two_column", "summary"]
            framework = "Mô hình 5E + Giải bài mẫu từng bước (Worked-Example)"
            preferred_elements = list(pack.preferred_elements)
            background_motif = pack.background_motif
            visual_style_prompt = pack.visual_style_prompt
        elif any(k in lower for k in ("code", "lập trình", "phần mềm", "dữ liệu", "mạng", "sql", "ai")):
            pack = BUILTIN_SUBJECT_PACKS["computer_science"]
            theme = "academic_dark"
            layouts = ["title", "image_split", "code_walkthrough", "two_column", "summary"]
            framework = "CDIO + Phân tích mã nguồn thực hành"
            preferred_elements = list(pack.preferred_elements)
            background_motif = pack.background_motif
            visual_style_prompt = pack.visual_style_prompt
        elif any(k in lower for k in ("y ", "dược", "lâm sàng", "bệnh", "điều trị", "sinh học")):
            pack = BUILTIN_SUBJECT_PACKS["natural_sciences"]
            theme = "modern_light"
            layouts = ["title", "image_split", "two_column", "bullets", "summary"]
            framework = "Lập luận lâm sàng qua ca bệnh (Case-Based Clinical Reasoning)"
            preferred_elements = list(pack.preferred_elements)
            background_motif = pack.background_motif
            visual_style_prompt = pack.visual_style_prompt
        elif any(
            k in lower
            for k in (
                "ngoại ngữ",
                "tiếng anh",
                "english",
                "tiếng nhật",
                "tiếng trung",
                "tiếng hàn",
                "tiếng pháp",
                "ielts",
                "toeic",
                "ngữ pháp",
                "từ vựng",
            )
        ):
            pack = BUILTIN_SUBJECT_PACKS["languages"]
            theme = "minimal_slate"
            layouts = ["title", "bullets", "two_column", "image_split", "summary"]
            framework = "PPP (Giới thiệu - Thực hành - Vận dụng) & Khung CEFR"
            preferred_elements = list(pack.preferred_elements)
            background_motif = pack.background_motif
            visual_style_prompt = pack.visual_style_prompt

        notes_hint = (
            f" Ưu tiên trọng tâm giáo viên nêu: {req.teaching_notes.strip()}."
            if req.teaching_notes.strip()
            else ""
        )

        return SubjectPackDraft(
            name=req.subject_name.strip(),
            description=(
                f"Gói cấu hình soạn bài chuyên biệt cho môn {req.subject_name.strip()} "
                f"(đối tượng: {req.target_audience.strip()})."
            )[:500],
            pedagogical_framework=framework,
            competency_standards=[
                f"Nắm vững hệ thống khái niệm cốt lõi của {req.subject_name.strip()} từ tài liệu gốc",
                "Phân tích được mối liên hệ giữa lý thuyết chuyên môn và tình huống áp dụng thực tế",
                "Nhận diện được các lưu ý quan trọng và sai sót thường gặp trong thực hành",
            ],
            slide_blueprint_rules=(
                "1. Mở đầu & bối cảnh thực tế của chủ đề (title) "
                "→ 2. Khái niệm nền tảng & minh họa trực quan (image_split / bullets) "
                "→ 3. Đối chiếu hai chiều hoặc quy trình xử lý (two_column) "
                "→ 4. Lưu ý trọng tâm & câu hỏi tự kiểm tra cuối bài (summary)."
            ),
            teacher_style_guidelines=(
                f"Giảng giải rõ ràng, phù hợp với trình độ '{req.target_audience.strip()}'. "
                "Mỗi slide tập trung giải quyết trọn vẹn 1 vấn đề, dùng thuật ngữ chuẩn xác trong học liệu."
                f"{notes_hint}"
            ),
            preferred_layouts=layouts,
            critic_rubric=[
                "100% định nghĩa, số liệu và quy trình chuyên môn phải có trong nguyên văn tài liệu gốc.",
                f"Cách diễn đạt và ví dụ vừa sức với đối tượng '{req.target_audience.strip()}'.",
                "Lời thuyết minh TTS mạch lạc, tự nhiên, không đọc vẹt nguyên văn gạch đầu dòng.",
            ],
            default_theme_name=theme,
            preferred_elements=preferred_elements,
            visual_style_prompt=visual_style_prompt,
            background_motif=background_motif,
            standards=BUILTIN_SUBJECT_PACKS["general"].standards.model_copy(deep=True),
        )
