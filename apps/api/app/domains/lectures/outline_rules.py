"""Quy tắc tính bằng code cho dàn ý: gợi ý số slide và chỉnh lại kết quả AI."""

from typing import TYPE_CHECKING, get_args

from app.core.config import settings
from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS, SubjectPack
from app.domains.lectures.schemas import OutlineSection
from app.domains.lectures.standards_check import LessonActivity, choose_lesson_structure

if TYPE_CHECKING:
    from app.domains.lectures.composer import ChapterBlueprint

ACTIVITIES = get_args(LessonActivity.model_fields["activity"].annotation)


def lesson_structure_of(
    pack: SubjectPack, curriculum_structure: list[LessonActivity] | None = None
) -> list[LessonActivity]:
    general = BUILTIN_SUBJECT_PACKS["general"].standards
    return choose_lesson_structure(curriculum_structure, pack.standards, general)


def slide_weight(activity: str, minutes: float) -> float:
    """Số slide ứng với một hoạt động dài `minutes` phút."""
    practice = activity in ("practice", "application")
    return minutes / (
        settings.SLIDE_MINUTES_PRACTICE if practice else settings.SLIDE_MINUTES_TEACHING
    )


def suggest_slide_count(duration_minutes: int, structure: list[LessonActivity]) -> int:
    # Khung tự tạo có thể không chia hết tiết, nên tính theo tỷ lệ giữa các hoạt động.
    total_share = sum(a.time_share for a in structure)
    if total_share:
        count = sum(
            slide_weight(a.activity, duration_minutes * a.time_share / total_share)
            for a in structure
        )
    else:
        count = slide_weight("knowledge", duration_minutes)
    return min(settings.SLIDE_SUGGESTED_MAX, max(settings.SLIDE_SUGGESTED_MIN, round(count)))


def apportion(weights: list[float], total: int, *, low: int, high: int) -> list[int]:
    """Chia `total` thành các số nguyên theo tỷ lệ `weights`, mỗi số trong [low, high].

    Người gọi bảo đảm low * len <= total <= high * len.
    """
    if not sum(weights):
        weights = [1.0] * len(weights)
    shares = [w * total / sum(weights) for w in weights]
    counts = [min(high, max(low, int(share))) for share in shares]
    indexes = range(len(counts))
    while sum(counts) < total:
        i = max((i for i in indexes if counts[i] < high), key=lambda i: shares[i] - counts[i])
        counts[i] += 1
    while sum(counts) > total:
        i = max((i for i in indexes if counts[i] > low), key=lambda i: counts[i] - shares[i])
        counts[i] -= 1
    return counts


def sanitize_outline(
    chapters: list["ChapterBlueprint"],
    *,
    valid_codes: set[str],
    objectives: list[str],
    duration_minutes: int,
) -> list[OutlineSection]:
    """Không tin kết quả AI: mã mục, yêu cầu cần đạt, số phút và số slide đều chỉnh lại."""
    size = len(chapters)
    minutes = apportion(
        [max(0, c.minutes) for c in chapters],
        duration_minutes,
        low=1 if duration_minutes >= size else 0,
        high=duration_minutes,
    )
    weights = [max(1, c.slide_count) for c in chapters]
    # Một phần tối đa 20 slide (OutlineSection), cả bài 3..30.
    total = min(max(sum(weights), 3, size), 30, 20 * size)
    slides = apportion(weights, total, low=1, high=20)
    allowed = {o.strip(): o for o in objectives}

    sections = []
    for i, chapter in enumerate(chapters):
        codes = [code.strip(" []") for code in chapter.source_section_ids]
        picked = [o.strip() for o in chapter.objectives]
        sections.append(
            OutlineSection(
                title=chapter.chapter_title.strip()[:200] or f"Phần {i + 1}",
                activity=chapter.activity if chapter.activity in ACTIVITIES else "knowledge",
                learning_goal=chapter.learning_goal,
                objectives=[allowed[o] for o in dict.fromkeys(picked) if o in allowed],
                minutes=minutes[i],
                slide_count=slides[i],
                source_section_ids=[c for c in dict.fromkeys(codes) if c in valid_codes],
            )
        )
    return sections
