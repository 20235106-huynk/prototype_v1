"""Phần tài liệu của một bài, và dấu vết nguồn để biết dàn ý hay slide đã cũ."""

import hashlib
import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import OutlineSection, RenderOptions
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import MaterialSection


async def lesson_sections(db: AsyncSession, lecture: Lecture) -> list[MaterialSection]:
    """Các mục đã đọc trong khoảng trang của bài."""
    if lecture.material_id is None:
        return []
    return await MaterialIndexer().list_sections(
        db,
        lecture.material_id,
        page_start=lecture.source_page_start,
        page_end=lecture.source_page_end,
    )


def _digest(value: Any) -> str:
    text = json.dumps(value, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def outline_source_hash(lecture: Lecture) -> str:
    """Đổi một trong các thông tin này thì dàn ý có thể cần làm lại."""
    options = RenderOptions.model_validate(lecture.render_options or {})
    return _digest(
        {
            "title": lecture.title,
            "grade_level": lecture.grade_level,
            "duration_minutes": lecture.duration_minutes,
            "teaching_goals": lecture.teaching_goals,
            "objectives": lecture.objectives,
            "subject_pack": lecture.subject_pack,
            "language": lecture.language,
            "material_id": str(lecture.material_id),
            "pages": [lecture.source_page_start, lecture.source_page_end],
            "target_slide_count": options.slide.target_slide_count,
        }
    )


def slides_source_hash(outline_json: list[dict[str, Any]]) -> str:
    # Chuẩn hóa để trường để trống và trường vắng mặt cho cùng một hash.
    return _digest([OutlineSection.model_validate(s).model_dump() for s in outline_json])
