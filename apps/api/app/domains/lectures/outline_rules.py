"""Quy tắc tính bằng code cho dàn ý: trần số slide và chỉnh lại kết quả AI."""

from collections.abc import Mapping
from typing import TYPE_CHECKING, get_args

from app.core.config import settings
from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS, SubjectPack
from app.domains.lectures.schemas import OutlineSection
from app.domains.lectures.standards_check import LessonActivity, choose_lesson_structure
from app.ports.registry import installed

if TYPE_CHECKING:
    from app.domains.lectures.composer import ChapterBlueprint

ACTIVITIES = get_args(LessonActivity.model_fields["activity"].annotation)


def lesson_type_structure(
    pack_id: str,
    lesson_type_id: str,
    activity_minutes: Mapping[str, int] | None = None,
    duration_minutes: int = 45,
) -> list[LessonActivity] | None:
    """Chuyển loại tiết đã chọn thành khung tiết dạy. Không còn gói hay loại tiết thì trả None."""
    if not lesson_type_id:
        return None
    module = installed().subjects.get(pack_id)
    if module is None:
        return None
    lesson_type = next((t for t in module.manifest.lesson_types if t.id == lesson_type_id), None)
    if lesson_type is None:
        return None
    use_minutes = bool(activity_minutes) and duration_minutes > 0
    return [
        LessonActivity(
            activity=a.role,
            label=a.label,
            time_share=(
                min(1.0, max(0.0, activity_minutes.get(a.id, 0) / duration_minutes))
                if use_minutes
                else a.time_share
            ),
        )
        for a in lesson_type.activities
    ]


def lesson_structure_of(
    pack: SubjectPack,
    curriculum_structure: list[LessonActivity] | None = None,
    chosen_lesson_type: list[LessonActivity] | None = None,
) -> list[LessonActivity]:
    if chosen_lesson_type:
        return chosen_lesson_type
    general = BUILTIN_SUBJECT_PACKS["general"].standards
    return choose_lesson_structure(curriculum_structure, pack.standards, general)


def slide_weight(activity: str, minutes: float) -> float:
    """Số slide ứng với một hoạt động dài `minutes` phút."""
    practice = activity in ("practice", "application")
    return minutes / (
        settings.SLIDE_MINUTES_PRACTICE if practice else settings.SLIDE_MINUTES_TEACHING
    )


def slide_rooms(outline: list[OutlineSection]) -> list[int]:
    """Số slide tối đa của từng phần.

    Phần giáo viên đã đặt số slide thì theo số đó. Các phần còn lại chia nhau chỗ còn trống của
    MAX_DECK_SLIDES theo số phút; đây chỉ là trần an toàn, không phải số slide cần soạn.
    """
    open_minutes = [float(s.minutes) for s in outline if s.slide_count is None]
    if not open_minutes:
        return [s.slide_count or 1 for s in outline]
    pinned = sum(s.slide_count or 0 for s in outline)
    left = max(settings.MAX_DECK_SLIDES - pinned, len(open_minutes))
    rooms = iter(apportion(open_minutes, left, low=1, high=left))
    return [s.slide_count or next(rooms) for s in outline]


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
    target_slide_count: int | None = None,
) -> list[OutlineSection]:
    """Không tin kết quả AI: mã mục, yêu cầu cần đạt, số phút và số slide đều chỉnh lại.

    Giáo viên không đặt số slide thì để trống, lúc soạn mới biết cần bao nhiêu.
    """
    size = len(chapters)
    minutes = apportion(
        [max(0, c.minutes) for c in chapters],
        duration_minutes,
        low=1 if duration_minutes >= size else 0,
        high=duration_minutes,
    )
    slides: list[int | None] = [None] * size
    if target_slide_count:
        weights = [
            float(c.slide_count or 0) or slide_weight(c.activity, m)
            for c, m in zip(chapters, minutes, strict=True)
        ]
        total = max(min(target_slide_count, settings.MAX_DECK_SLIDES), size)
        slides = [*apportion(weights, total, low=1, high=total)]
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
