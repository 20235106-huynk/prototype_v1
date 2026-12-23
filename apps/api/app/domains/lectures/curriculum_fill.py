"""Điền sẵn thông tin bài giảng từ một bài trong chương trình dạy (PR-FLOW-12)."""

import re
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.curricula.models import Curriculum, CurriculumItem, CurriculumStatus
from app.domains.lectures.editing import check_page_range, invalid
from app.domains.lectures.standards_check import LessonActivity
from app.domains.materials.models import LearningMaterial

MINUTES_PER_PERIOD = 45
# "84", "84-88", "tr. 84–88". Dạng khác (nhiều đoạn, chữ số La Mã) thì không đoán.
PAGE_LABEL = re.compile(
    r"\s*(?:(?:trang|tr|pp|p)\.?\s*)?(\d+)(?:\s*[-–—]\s*(\d+))?\s*", re.IGNORECASE
)


async def find_visible_item(
    db: AsyncSession, item_id: UUID, user_id: UUID
) -> tuple[CurriculumItem, Curriculum] | None:
    """Bài thuộc chương trình mà `user_id` (chủ bài giảng) đang được xem."""
    public = Curriculum.is_public & (Curriculum.status == CurriculumStatus.READY)
    row = (
        await db.execute(
            select(CurriculumItem, Curriculum)
            .join(Curriculum, CurriculumItem.curriculum_id == Curriculum.id)
            .where(CurriculumItem.id == item_id, or_(Curriculum.user_id == user_id, public))
        )
    ).first()
    return None if row is None else (row[0], row[1])


async def lesson_structure_for(
    db: AsyncSession, item_id: UUID | None, user_id: UUID
) -> list[LessonActivity] | None:
    """Khung tiết của chương trình gắn với bài.

    None khi không còn dùng được (đã xóa, chuyển riêng tư, bỏ duyệt) hoặc không quy định khung:
    bài giảng khi đó theo khung của gói môn.
    """
    found = None if item_id is None else await find_visible_item(db, item_id, user_id)
    if found is None or found[1].status != CurriculumStatus.READY:
        return None
    return [LessonActivity.model_validate(a) for a in found[1].lesson_structure or []] or None


async def get_usable_item(
    db: AsyncSession, item_id: UUID, user_id: UUID
) -> tuple[CurriculumItem, Curriculum]:
    """Bài được phép gắn vào bài giảng: chương trình của mình hoặc công khai, và đã duyệt."""
    found = await find_visible_item(db, item_id, user_id)
    if found is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bài trong chương trình."
        )
    if found[1].status != CurriculumStatus.READY:
        raise invalid("Chương trình chưa được duyệt. Hãy duyệt bảng trước khi dùng.")
    return found


def lesson_fields(item: CurriculumItem, curriculum: Curriculum) -> dict[str, Any]:
    """Các thông tin chép sang bài giảng. Ô chương trình để trống thì không chép."""
    fields: dict[str, Any] = {}
    # Tên bài trong chương trình dài hơn cột title của bài giảng.
    if title := item.lesson_title.strip()[:200].strip():
        fields["title"] = title
    if curriculum.grade_level:
        fields["grade_level"] = curriculum.grade_level
    if objectives := [text for o in item.objectives if (text := o.strip())]:
        fields["objectives"] = objectives
    if item.periods:
        fields["duration_minutes"] = min(240, max(5, item.periods * MINUTES_PER_PERIOD))
    return fields


def suggested_pages(item: CurriculumItem, material: LearningMaterial | None) -> dict[str, int]:
    """Khoảng trang gợi ý từ cột trang nguồn; không hợp với học liệu thì bỏ qua."""
    match = PAGE_LABEL.fullmatch(item.page_label or "")
    if material is None or match is None:
        return {}
    start = int(match[1])
    end = int(match[2] or start)
    if start < 1:
        return {}
    try:
        check_page_range(material, start, end)
    except HTTPException:
        return {}
    return {"source_page_start": start, "source_page_end": end}
