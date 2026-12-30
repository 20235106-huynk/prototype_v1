import logging
import re
import secrets
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Literal, get_args
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User, UserRole
from app.domains.lectures.models import CustomSubjectPack
from app.domains.lectures.standards_check import (
    LessonActivity,
    SubjectStandards,
    load_default_standards,
)
from app.domains.lectures.standards_check import (
    Requirement as StandardsRequirement,
)
from app.media.slide_spec import (
    BackgroundMotif,
    ThemeTokens,
    all_element_types,
    resolve_theme,
)
from app.ports.contract import SubjectModule
from app.ports.registry import Registry, installed

logger = logging.getLogger(__name__)

_DEFAULT_STANDARDS = load_default_standards()

# Phong cách vẽ hình dùng chung cho hai gói (spec/04 mục 3.3).
_SCIENCE_IMAGE_STYLE = (
    "clean scientific vector illustration, crisp edges, isolated object on solid plain background, "
    "high contrast, no text, no numbers"
)
_SOCIAL_IMAGE_STYLE = (
    "clean editorial infographic illustration, balanced warm academic palette, isolated subject, "
    "no text"
)


@dataclass(frozen=True)
class SubjectPack:
    """Teaching preset for a discipline: structure rules, style notes, and review criteria."""

    id: str
    name: str
    description: str
    pedagogical_framework: str
    competency_standards: list[str]
    slide_blueprint_rules: str
    teacher_style_guidelines: str
    preferred_layouts: list[str]
    critic_rubric: list[str]
    default_theme: ThemeTokens = field(default_factory=ThemeTokens)
    preferred_elements: list[str] = field(default_factory=list)  # tên khối trong slide_spec.py
    visual_style_prompt: str = ""
    background_motif: BackgroundMotif = "none"
    standards: SubjectStandards = field(default_factory=SubjectStandards)
    source: Literal["builtin", "custom"] = "builtin"
    owner_id: UUID | None = None
    is_public: bool = True


BUILTIN_SUBJECT_PACKS: dict[str, SubjectPack] = {
    "general": SubjectPack(
        id="general",
        name="Tổng quát (Bloom's Taxonomy)",
        description="Phù hợp cho bài đọc tổng hợp, báo cáo và giáo trình đại cương.",
        pedagogical_framework="Bloom's Taxonomy (Nhận biết → Thông hiểu → Vận dụng → Phân tích)",
        competency_standards=[
            "Xác định đúng khái niệm trọng tâm và mục tiêu bài học",
            "Giải thích mối liên hệ giữa các ý chính trong tài liệu",
            "Liên hệ kiến thức vào ví dụ thực tế hoặc câu hỏi ôn tập",
        ],
        slide_blueprint_rules=(
            "1. Mở đầu & mục tiêu (title) → 2. Khái niệm nền tảng (bullets / image_split) "
            "→ 3. Phân tích & đối chiếu (two_column) → 4. Tóm tắt & câu hỏi tự ôn (summary)."
        ),
        teacher_style_guidelines=(
            "Trình bày mạch lạc, mỗi slide gói gọn 1 ý lớn với tối đa 4-5 gạch đầu dòng rõ nghĩa."
        ),
        preferred_layouts=["title", "bullets", "image_split", "two_column", "summary"],
        critic_rubric=[
            "Mọi số liệu và khái niệm đều lấy từ nguyên văn mục nguồn, không tự suy diễn thêm.",
            "Thứ tự giảng đi từ dễ đến khó theo thang nhận thức Bloom.",
            "Lời giảng TTS tự nhiên như lời thầy cô nói trên lớp, không đọc chép nguyên chữ trên slide.",
        ],
        default_theme=resolve_theme("academic_dark"),
        preferred_elements=["objective_list", "key_takeaways", "mini_quiz"],
        visual_style_prompt="",
        background_motif="none",
        standards=_DEFAULT_STANDARDS["general"],
    ),
    "stem_math_physics": SubjectPack(
        id="stem_math_physics",
        name="Toán – Lý – Hóa – Kỹ thuật (5E & Ví dụ mẫu)",
        description="Dành cho tài liệu có định lý, phương trình LaTeX, chứng minh và bài giải mẫu.",
        pedagogical_framework="Mô hình 5E + Giải bài mẫu từng bước (Worked-Example)",
        competency_standards=[
            "Hiểu ý nghĩa bản chất và điều kiện áp dụng của công thức",
            "Theo dõi được từng bước biến đổi trong bài toán mẫu",
            "Tránh được các lỗi sai dấu, đơn vị hoặc nhầm điều kiện thường gặp",
        ],
        slide_blueprint_rules=(
            "1. Đặt vấn đề thực tế (title) → 2. Định lý & công thức LaTeX (formula_walkthrough) "
            "→ 3. Hình dung trực quan / đồ thị (image_split) "
            "→ 4. Giải mẫu từng bước (two_column / formula_walkthrough) "
            "→ 5. Lưu ý lỗi hay gặp & tóm tắt (summary)."
        ),
        teacher_style_guidelines=(
            "Tách công thức chính vào trường `formula_latex` (cú pháp LaTeX chuẩn). "
            "Giải thích ý nghĩa từng đại lượng trước khi đi vào bước tính toán."
        ),
        preferred_layouts=["title", "formula_walkthrough", "image_split", "two_column", "summary"],
        critic_rubric=[
            "Công thức LaTeX, hằng số, dấu và đơn vị khớp hoàn toàn với tài liệu gốc.",
            "Giải thích rõ ý nghĩa ký hiệu, không đưa quá 1 định lý lớn vào cùng một slide.",
        ],
        default_theme=resolve_theme("stem_blueprint"),
        preferred_elements=["theorem_box", "formula_legend", "step_derivation", "pitfall_alert"],
        visual_style_prompt=_SCIENCE_IMAGE_STYLE,
        background_motif="blueprint_grid",
        standards=_DEFAULT_STANDARDS["stem_math_physics"],
    ),
    "natural_sciences": SubjectPack(
        id="natural_sciences",
        name="Sinh học – Địa lý – KHTN (5E & Quan sát)",
        description=(
            "Dành cho bài học về hiện tượng tự nhiên, cấu tạo, cơ chế, phân bố và thực tiễn."
        ),
        pedagogical_framework=(
            "Mô hình 5E (Quan sát hiện tượng → Cấu tạo/Cơ chế → Liên hệ thực tiễn)"
        ),
        competency_standards=[
            "Mô tả đúng hiện tượng, cấu tạo hoặc cơ chế/quá trình theo tài liệu gốc",
            "Đọc hiểu sơ đồ, hình ảnh hoặc số liệu quan sát được cung cấp",
            "Liên hệ kiến thức tự nhiên vào tình huống thực tiễn",
        ],
        slide_blueprint_rules=(
            "1. Quan sát hiện tượng (title / visual_focus) "
            "→ 2. Cấu tạo / cơ chế / phân bố (image_split / visual_focus) "
            "→ 3. So sánh hoặc chuỗi quá trình (two_column) "
            "→ 4. Liên hệ thực tiễn & câu hỏi củng cố (summary)."
        ),
        teacher_style_guidelines=(
            "Dẫn dắt từ hiện tượng gần gũi sang cơ chế giải thích. "
            "Không bật hình vẽ TikZ Toán–Lý–Hóa; ưu tiên hình gốc trong tài liệu hoặc ảnh minh họa."
        ),
        preferred_layouts=["title", "visual_focus", "image_split", "two_column", "summary"],
        critic_rubric=[
            "Cơ chế, đặc điểm cấu tạo và số liệu quan sát bám sát nguyên văn tài liệu.",
            "Có kết nối rõ ràng giữa kiến thức và hiện tượng thực tế.",
        ],
        default_theme=resolve_theme("modern_light"),
        preferred_elements=["flow_diagram", "stat_cards", "cause_effect_matrix"],
        visual_style_prompt=_SCIENCE_IMAGE_STYLE,
        background_motif="none",
        standards=_DEFAULT_STANDARDS["natural_sciences"],
    ),
    "computer_science": SubjectPack(
        id="computer_science",
        name="CNTT & Lập trình (CDIO + Đọc hiểu code)",
        description="Dành cho thuật toán, kiến trúc phần mềm, hệ thống phân tán và AI/ML.",
        pedagogical_framework="CDIO (Hình thành - Thiết kế - Triển khai - Vận hành)",
        competency_standards=[
            "Nắm được kiến trúc tổng thể, luồng dữ liệu và đánh đổi kỹ thuật (trade-offs)",
            "Đọc hiểu từng dòng mã nguồn minh họa",
            "Biết cách áp dụng vào bài toán thực tế",
        ],
        slide_blueprint_rules=(
            "1. Bài toán & mục tiêu (title) → 2. Kiến trúc & luồng dữ liệu (image_split) "
            "→ 3. Đọc hiểu mã nguồn / thuật toán (code_walkthrough) "
            "→ 4. So sánh phương án & độ phức tạp (two_column) → 5. Lưu ý thực tế & chốt bài (summary)."
        ),
        teacher_style_guidelines=(
            "Đưa đoạn code ngắn gọn (tối đa 12-15 dòng) vào `code_block` kèm `code_language`. "
            "Trong lời giảng TTS, giải thích luồng chạy và lý do viết như vậy."
        ),
        preferred_layouts=["title", "image_split", "code_walkthrough", "two_column", "summary"],
        critic_rubric=[
            "Tên hàm, thư viện, độ phức tạp Big-O và kiến trúc đúng theo tài liệu gốc.",
            "Đoạn code đủ ngắn để đọc rõ trên khung 16:9 và ăn khớp với lời giảng.",
        ],
        default_theme=resolve_theme("academic_dark"),
        preferred_elements=[
            "code_spotlight",
            "io_trace",
            "flow_diagram",
            "complexity_chips",
            "pitfall_alert",
        ],
        visual_style_prompt=(
            "minimalist isometric tech vector icon, clean geometric shapes, "
            "isolated subject on plain background, no text"
        ),
        background_motif="terminal_dots",
        standards=_DEFAULT_STANDARDS["computer_science"],
    ),
    "literature_history": SubjectPack(
        id="literature_history",
        name="Ngữ văn – Lịch sử (Tư liệu & Phân tích)",
        description=(
            "Dành cho tác phẩm văn học, sự kiện lịch sử, diễn biến và dẫn chứng tư liệu gốc."
        ),
        pedagogical_framework="Khám phá tư liệu (Bối cảnh → Trích dẫn gốc → Phân tích & Ý nghĩa)",
        competency_standards=[
            "Nắm đúng bối cảnh tác phẩm hoặc sự kiện lịch sử và các mốc thời gian chính",
            "Trích dẫn chính xác dẫn chứng nguyên văn từ tài liệu nguồn",
            "Phân tích được nội dung, diễn biến và ý nghĩa kèm câu hỏi suy ngẫm",
        ],
        slide_blueprint_rules=(
            "1. Bối cảnh tác phẩm / sự kiện (title) "
            "→ 2. Trích dẫn tư liệu / văn bản gốc (two_column / bullets) "
            "→ 3. Phân tích diễn biến / giá trị nội dung, nghệ thuật (two_column / bullets) "
            "→ 4. Ý nghĩa & câu hỏi suy ngẫm (summary)."
        ),
        teacher_style_guidelines=(
            "Ưu tiên trích dẫn ngắn gọn đúng nguyên văn, giữ chính xác mốc năm và nhân vật. "
            "Lời giảng giàu mạch kể và gợi mở câu hỏi cảm nhận, suy ngẫm."
        ),
        preferred_layouts=["title", "two_column", "bullets", "summary"],
        critic_rubric=[
            "Mốc thời gian, tên nhân vật, tác phẩm và câu trích dẫn đúng nguyên văn tài liệu.",
            "Không tự suy diễn thêm sự kiện hay nhận định lịch sử không có căn cứ nguồn.",
        ],
        default_theme=resolve_theme("minimal_slate"),
        preferred_elements=["stat_cards", "timeline_strip", "cause_effect_matrix", "source_quote"],
        visual_style_prompt=_SOCIAL_IMAGE_STYLE,
        background_motif="editorial_lines",
        standards=_DEFAULT_STANDARDS["literature_history"],
    ),
    "humanities_business": SubjectPack(
        id="humanities_business",
        name="Kinh tế – Xã hội – Pháp luật – Quản trị (Phân tích tình huống)",
        description="Dành cho kinh tế học, quản trị kinh doanh, pháp luật và khoa học xã hội.",
        pedagogical_framework="Học qua tình huống (Case-Based Learning)",
        competency_standards=[
            "Nắm vững bối cảnh và khung lý thuyết nền tảng",
            "Phân tích quan hệ nguyên nhân - kết quả hoặc so sánh các góc nhìn",
            "Rút ra bài học thực tiễn từ tình huống trong tài liệu",
        ],
        slide_blueprint_rules=(
            "1. Bối cảnh & câu hỏi mở (title) → 2. Khung lý thuyết (bullets / image_split) "
            "→ 3. Đối chiếu ưu/nhược điểm hoặc các góc nhìn (two_column) "
            "→ 4. Bài học từ tình huống thực tế (bullets) → 5. Kết luận (summary)."
        ),
        teacher_style_guidelines=(
            "Dẫn dắt theo mạch phân tích nhân quả, nêu dẫn chứng cụ thể từ tài liệu. "
            "Không tự thêm số liệu thống kê, mốc năm hay điều luật ngoài văn bản gốc."
        ),
        preferred_layouts=["title", "bullets", "two_column", "image_split", "summary"],
        critic_rubric=[
            "Số liệu, mốc thời gian, điều luật và tình huống đều có mặt trong nguyên văn tài liệu.",
            "Thể hiện rõ lập luận so sánh hoặc nguyên nhân - kết quả.",
        ],
        default_theme=resolve_theme("modern_light"),
        preferred_elements=["stat_cards", "timeline_strip", "cause_effect_matrix", "source_quote"],
        visual_style_prompt=_SOCIAL_IMAGE_STYLE,
        background_motif="editorial_lines",
        standards=_DEFAULT_STANDARDS["humanities_business"],
    ),
    "languages": SubjectPack(
        id="languages",
        name="Ngoại ngữ (CEFR + Giao tiếp)",
        description="Dành cho bài học từ vựng, ngữ pháp, đọc hiểu và mẫu câu giao tiếp.",
        pedagogical_framework="PPP (Giới thiệu - Thực hành - Vận dụng) & Khung CEFR",
        competency_standards=[
            "Nhận biết và dùng đúng từ vựng, cấu trúc câu mục tiêu",
            "Phân biệt ngữ cảnh dùng câu tự nhiên và lỗi thường mắc",
            "Tự đặt câu hoặc thực hành hội thoại theo mẫu",
        ],
        slide_blueprint_rules=(
            "1. Chủ đề & mục tiêu bài học (title) → 2. Từ vựng / cấu trúc câu chính (bullets) "
            "→ 3. Đối chiếu cách dùng Đúng vs Sai (two_column) "
            "→ 4. Tình huống hội thoại minh họa (image_split) → 5. Ôn tập nhanh (summary)."
        ),
        teacher_style_guidelines=(
            "Trình bày rõ công thức câu kèm ví dụ song ngữ dễ hiểu. "
            "Lời giảng có nhịp đọc vừa phải, nhắc kỹ các lỗi người học hay nhầm."
        ),
        preferred_layouts=["title", "bullets", "two_column", "image_split", "summary"],
        critic_rubric=[
            "Từ vựng, quy tắc ngữ pháp và câu ví dụ bám đúng bài học gốc.",
            "Có ghi chú rõ những lỗi sai phổ biến cần tránh.",
        ],
        default_theme=resolve_theme("minimal_slate"),
        preferred_elements=[
            "vocab_card",
            "grammar_pattern",
            "dialogue_bubbles",
            "error_correction_pair",
        ],
        visual_style_prompt=(
            "friendly modern textbook character illustration, expressive, flat vector style, "
            "isolated on plain background, no speech bubbles"
        ),
        background_motif="clean_cards",
        standards=_DEFAULT_STANDARDS["languages"],
    ),
}


def _record_standards(record: CustomSubjectPack) -> SubjectStandards:
    try:
        return SubjectStandards.model_validate(record.standards_json or {})
    except ValidationError:
        # Một gói hỏng dữ liệu không được làm sập danh sách gói của mọi người.
        logger.warning("standards_json của gói %s không hợp lệ", record.slug, exc_info=True)
        return SubjectStandards()


def _known_elements(raw: Any) -> list[str]:
    """Bỏ giá trị lạ. Form ở /admin ghi null khi ô bị xóa trắng."""
    if not isinstance(raw, list):
        return []
    allowed = all_element_types()
    return [kind for kind in raw if isinstance(kind, str) and kind in allowed]


def custom_record_to_pack(record: CustomSubjectPack) -> SubjectPack:
    return SubjectPack(
        id=record.slug,
        name=record.name,
        description=record.description,
        pedagogical_framework=record.pedagogical_framework,
        competency_standards=list(record.competency_standards or []),
        slide_blueprint_rules=record.slide_blueprint_rules,
        teacher_style_guidelines=record.teacher_style_guidelines,
        preferred_layouts=list(record.preferred_layouts or ["title", "bullets", "summary"]),
        critic_rubric=list(record.critic_rubric or []),
        default_theme=resolve_theme(record.default_theme_name),
        # Giá trị lạ thì bỏ, để một gói hỏng không làm sập danh sách gói.
        preferred_elements=_known_elements(record.preferred_elements),
        visual_style_prompt=record.visual_style_prompt,
        background_motif=(
            record.background_motif
            if record.background_motif in get_args(BackgroundMotif)
            else "none"
        ),
        standards=_record_standards(record),
        source="custom",
        owner_id=record.user_id,
        is_public=record.is_public,
    )


def build_pack_slug(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name.replace("đ", "d").replace("Đ", "D"))
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    base = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")[:42] or "subject"
    return f"custom-{base}-{secrets.token_hex(3)}"


async def publish_pack(db: AsyncSession, pack: CustomSubjectPack) -> CustomSubjectPack:
    """Công khai gói và trả về gói công khai. Không commit.

    Gói của Admin thì bật thẳng. Gói của giáo viên thì tạo bản sao, gói gốc không đổi. Bản sao
    không gắn với tài khoản nào, để xóa tài khoản Admin không làm mất nó; mọi Admin đều sửa được.
    Đã có bản sao thì 409, để không ghi đè những gì Admin đã sửa trên bản sao.
    """
    owner = await db.get(User, pack.user_id) if pack.user_id else None
    if pack.is_public or owner is None or owner.role == UserRole.ADMIN:
        pack.is_public = True
        return pack

    own_columns = {"id", "user_id", "slug", "is_public", "created_at", "updated_at"}
    content = {
        column.key: getattr(pack, column.key)
        for column in CustomSubjectPack.__table__.columns
        if column.key not in own_columns
    }
    # Slug suy ra từ gói gốc và là duy nhất trong DB, nên mỗi gói chỉ có một bản sao.
    slug = f"public-{pack.slug.removeprefix('custom-')}"
    copy = CustomSubjectPack(**content, user_id=None, slug=slug, is_public=True)
    try:
        async with db.begin_nested():
            db.add(copy)
    except IntegrityError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Gói này đã có bản sao ({slug}). Hãy sửa bản đó, hoặc xóa nó rồi "
            "công khai lại.",
        ) from error
    return copy


_installed_cache: tuple[Registry, dict[str, SubjectPack]] | None = None


def _module_to_pack(module: SubjectModule) -> SubjectPack:
    manifest = module.manifest
    teaching = manifest.teaching
    first_lesson = manifest.lesson_types[0]
    standards = SubjectStandards(
        lesson_structure=[
            LessonActivity(
                activity=activity.role,
                label=activity.label,
                time_share=activity.time_share,
            )
            for activity in first_lesson.activities
        ],
        required_inputs=[
            StandardsRequirement(
                label=item.label,
                keywords=list(item.keywords),
                signal=item.signal,
            )
            for item in teaching.required_inputs
        ],
        required_outputs=[
            StandardsRequirement(
                label=item.label,
                keywords=list(item.keywords),
                signal=item.signal,
            )
            for item in teaching.required_outputs
        ],
        figure_kinds=list(teaching.figure_kinds),  # type: ignore[arg-type]
    )
    return SubjectPack(
        id=manifest.id,
        name=manifest.name,
        description=teaching.description,
        pedagogical_framework=teaching.framework,
        competency_standards=list(teaching.competencies),
        slide_blueprint_rules=teaching.slide_rules,
        teacher_style_guidelines=teaching.style_guidelines,
        preferred_layouts=list(teaching.preferred_layouts),
        critic_rubric=list(teaching.critic_rubric),
        default_theme=resolve_theme(teaching.default_theme),
        preferred_elements=list(teaching.preferred_elements),
        visual_style_prompt=teaching.visual_style_prompt,
        background_motif=teaching.background_motif,  # type: ignore[arg-type]
        standards=standards,
        source="builtin",
    )


def _installed_subject_packs() -> dict[str, SubjectPack]:
    """Chuyển các gói đang cắm thành SubjectPack, giữ lại theo bản registry hiện hành."""
    global _installed_cache
    registry = installed()
    if _installed_cache is None or _installed_cache[0] is not registry:
        _installed_cache = (
            registry,
            {pack_id: _module_to_pack(module) for pack_id, module in registry.subjects.items()},
        )
    return _installed_cache[1]


def is_builtin_pack(pack_id: str) -> bool:
    """Đúng với gói đang cắm qua cổng và 7 gói dựng sẵn cũ."""
    return pack_id in _installed_subject_packs() or pack_id in BUILTIN_SUBJECT_PACKS


def list_builtin_packs() -> list[SubjectPack]:
    plugged = _installed_subject_packs()
    old = [pack for pack_id, pack in BUILTIN_SUBJECT_PACKS.items() if pack_id not in plugged]
    return [*plugged.values(), *old]


async def list_available_packs(
    db: AsyncSession,
    user_id: UUID | None = None,
) -> list[SubjectPack]:
    packs = list_builtin_packs()
    conditions = [CustomSubjectPack.is_public.is_(True)]
    if user_id is not None:
        conditions.append(CustomSubjectPack.user_id == user_id)

    result = await db.execute(
        select(CustomSubjectPack)
        .where(or_(*conditions))
        .order_by(CustomSubjectPack.created_at.desc())
    )
    for row in result.scalars().all():
        packs.append(custom_record_to_pack(row))
    return packs


async def find_subject_pack(
    db: AsyncSession,
    pack_id: str,
    user_id: UUID | None = None,
) -> SubjectPack | None:
    """Gói đang cắm, gói dựng sẵn, gói công khai hoặc gói của chính user. Không thấy thì None."""
    plugged = _installed_subject_packs()
    if pack_id in plugged:
        return plugged[pack_id]
    if pack_id in BUILTIN_SUBJECT_PACKS:
        return BUILTIN_SUBJECT_PACKS[pack_id]

    result = await db.execute(
        select(CustomSubjectPack).where(CustomSubjectPack.slug == pack_id)
    )
    record = result.scalar_one_or_none()
    if record and (record.is_public or (user_id is not None and record.user_id == user_id)):
        return custom_record_to_pack(record)
    return None


async def resolve_subject_pack(
    db: AsyncSession,
    pack_id: str,
    user_id: UUID | None = None,
) -> SubjectPack:
    pack = await find_subject_pack(db, pack_id, user_id)
    return pack or _installed_subject_packs().get("general") or BUILTIN_SUBJECT_PACKS["general"]
