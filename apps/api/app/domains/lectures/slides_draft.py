"""Bản nháp của lần chạy `slides`, để ARQ chạy lại thì khỏi gọi LLM lần nữa."""

import hashlib
import logging
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.lectures.curriculum_fill import lesson_structure_for
from app.domains.lectures.models import Lecture
from app.domains.lectures.packs import resolve_subject_pack
from app.domains.lectures.schemas import OutlineSection, RenderOptions
from app.domains.lectures.source import (
    lesson_sections,
    outline_source_hash,
    slides_source_hash,
    unsectioned_text,
)
from app.domains.lectures.source_images import lesson_images
from app.media.slide_spec import SlideDeckSpec

logger = logging.getLogger(__name__)


class SlidesDraft(BaseModel):
    """Lưu trong LectureJob.deck_snapshot, chưa phải slide của bài cho tới khi finish_run."""

    input_hash: str
    outline: list[OutlineSection]
    deck: SlideDeckSpec
    trace: list[dict[str, Any]]


async def slides_input_hash(db: AsyncSession, lecture: Lecture, *, quick: bool) -> str:
    """Dấu vết của bài và tài liệu đưa cho AI khi soạn slide; khác đi thì bỏ bản nháp.

    Không gồm prompt và model: deploy đổi chúng thì bản nháp vẫn đúng với bài, soạn lại chỉ tốn
    thêm tiền. extracted_text chỉ tính khi tài liệu chưa chia mục; có mục rồi thì AI chỉ đọc các
    mục, nên đọc thêm trang ngoài bài không làm mất bản nháp.
    """
    sections = await lesson_sections(db, lecture)
    if quick:
        # Dàn ý do chính lần chạy này đề xuất, theo khung tiết của chương trình.
        plan = await lesson_structure_for(db, lecture.curriculum_item_id, lecture.user_id)
    else:
        plan = slides_source_hash(lecture.outline_json)
    value = [
        outline_source_hash(lecture),
        plan,
        lecture.include_images,
        RenderOptions.model_validate(lecture.render_options or {}).slide,
        await resolve_subject_pack(db, lecture.subject_pack, user_id=lecture.user_id),
        [(s.section_code, s.heading, s.page_start, s.page_end, s.content) for s in sections]
        or await unsectioned_text(db, lecture),
        await lesson_images(db, lecture),
    ]
    return hashlib.sha256(repr(value).encode()).hexdigest()


def usable_draft(saved: dict[str, Any] | None, input_hash: str) -> SlidesDraft | None:
    """Bản nháp của lượt chạy trước, nếu được soạn từ đúng đầu vào hiện tại."""
    if not saved:
        return None
    try:
        draft = SlidesDraft.model_validate(saved)
    except ValidationError:
        # Bản nháp do phiên bản code cũ lưu, trước khi deploy.
        logger.warning("Ignoring an unreadable slides draft", exc_info=True)
        return None
    return draft if draft.input_hash == input_hash else None
