"""Job AI tách bảng chương trình dạy."""

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.storage import get_private_storage
from app.domains.curricula import extraction
from app.domains.curricula.models import Curriculum, CurriculumItem, CurriculumStatus
from app.domains.curricula.service import fail_extraction

logger = logging.getLogger(__name__)

# Ngắn hơn job_timeout của ARQ để kịp hoàn tiền, và ngắn hơn STALE_AFTER nên không cần heartbeat.
EXTRACT_TIMEOUT_SEC = 900


async def _start(curriculum_id: UUID) -> str | None:
    """Đánh dấu worker đã nhận việc. Trả khóa file nguồn, None nếu không còn phải tách."""
    async with AsyncSessionLocal() as db:
        curriculum = await db.scalar(
            select(Curriculum).where(Curriculum.id == curriculum_id).with_for_update()
        )
        if curriculum is None or curriculum.status != CurriculumStatus.EXTRACTING:
            return None
        # Job có thể đã chờ lâu trong hàng đợi; reaper tính từ lúc này.
        curriculum.updated_at = curriculum.extraction_started_at = datetime.now(UTC)
        await db.commit()
        return curriculum.storage_key


async def _save(curriculum_id: UUID, result: extraction.Extraction) -> bool:
    async with AsyncSessionLocal() as db:
        curriculum = await db.scalar(
            select(Curriculum).where(Curriculum.id == curriculum_id).with_for_update()
        )
        # Đã bị xóa hoặc thu hồi và hoàn tiền thì không ghi nữa.
        if curriculum is None or curriculum.status != CurriculumStatus.EXTRACTING:
            return False
        db.add_all(
            CurriculumItem(curriculum_id=curriculum_id, **item.model_dump(exclude={"id"}))
            for item in result.items
        )
        if result.lesson_structure:
            curriculum.lesson_structure = [a.model_dump() for a in result.lesson_structure]
        curriculum.status = CurriculumStatus.DRAFT
        await db.commit()
    return True


async def extract_curriculum(
    ctx: dict[str, Any],
    curriculum_id: str,
    page_start: int | None = None,
    page_end: int | None = None,
) -> str:
    """Lỗi hoặc quá giờ thì đặt failed và hoàn tiền.

    Worker tắt chủ động thì CancelledError bay thẳng ra ngoài, không hoàn, để ARQ chạy lại.
    """
    target = UUID(curriculum_id)
    storage_key = await _start(target)
    if storage_key is None:
        return "skipped"

    deadline = asyncio.timeout(EXTRACT_TIMEOUT_SEC)
    try:
        async with deadline:
            content = await get_private_storage().download_bytes(storage_key)
            page_range = (page_start, page_end) if page_start and page_end else None
            text = await extraction.read_source(storage_key, content, page_range)
            result = await extraction.extract_items(text)
            saved = await _save(target, result)
    except Exception as error:
        if deadline.expired():
            reason = "Quá thời gian xử lý."
        elif isinstance(error, extraction.ExtractionError):
            reason = str(error)
        elif (
            isinstance(error, HTTPException)
            and error.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        ):
            reason = str(error.detail)  # lỗi do file, câu báo viết cho giáo viên
        else:
            reason = "Hệ thống gặp lỗi khi tách bảng."
        async with AsyncSessionLocal() as db:
            await fail_extraction(db, curriculum_id=target, reason=reason)
        raise
    return "completed" if saved else "skipped"
