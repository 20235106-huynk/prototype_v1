"""Job đọc tài liệu cần OCR nhiều trang (PR-PIPE-02)."""

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import literal, select, update
from sqlalchemy.dialects.postgresql import JSONB

from app.core.database import AsyncSessionLocal
from app.core.storage import get_private_storage
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.indexing import DraftOCR, fail, finish, is_active
from app.domains.materials.models import LearningMaterial
from app.domains.materials.parser import DocumentProcessor, pages_in
from app.domains.materials.reading import append_pages, no_text_error, read_pages, store_images
from app.workers.common import DB_ERRORS

logger = logging.getLogger(__name__)

# 30 trang, mỗi lúc 3 trang, mỗi trang tới 1 phút là 10 phút, cộng phần tóm tắt các mục. Phải
# ngắn hơn job_timeout của ARQ để kịp đặt failed, và ngắn hơn STALE_AFTER của reaper.
INDEX_TIMEOUT_SEC = 1200
# Trang đã đủ chữ được chờ OCR lâu hơn trong request (60 giây), vì không ai ngồi đợi: đủ để GPU
# khởi động nguội rồi đọc, và bằng thời hạn mặc định của RunpodQueueClient. Trang đầu tiên quá hạn
# thì các trang loại này còn lại được bỏ qua, nên tối đa chỉ mất một lần chờ.
OPTIONAL_OCR_TIMEOUT_SEC = 300.0


class ReadingStopped(Exception):
    """Tài liệu đã bị xóa, hoặc lần đọc đã bị thu hồi hay thay bằng lần khác."""


async def _touch(material_id: UUID, run_id: UUID, **values: Any) -> LearningMaterial:
    """Báo lần đọc còn sống và ghi thêm `values`."""
    async with AsyncSessionLocal() as db:
        material = await db.scalar(
            update(LearningMaterial)
            .where(is_active(material_id, run_id))
            .values(indexing_updated_at=datetime.now(UTC), **values)
            .returning(LearningMaterial)
        )
        await db.commit()
    if material is None:
        raise ReadingStopped
    return material


async def _read(material_id: UUID, run_id: UUID) -> None:
    material = await _touch(material_id, run_id, indexing_started_at=datetime.now(UTC))

    async def save_page(label: str, markdown: str) -> None:
        page = literal({label: markdown.replace("\x00", "")}, JSONB)
        try:
            await _touch(material_id, run_id, ocr_draft=LearningMaterial.ocr_draft.op("||")(page))
        except DB_ERRORS:
            # Thiếu bản nháp chỉ làm lần đọc lại tốn hơn, không đáng bỏ cả lần này.
            logger.warning("Could not save %s of material %s", label, material_id, exc_info=True)

    content = await get_private_storage().download_bytes(material.storage_key)
    request = material.indexing_request
    requested = set(range(request["page_start"], request["page_end"] + 1))
    pages = requested - pages_in(material.pages_read or [])
    processor = DocumentProcessor(
        DraftOCR(material.ocr_draft, save_page), optional_ocr_timeout=OPTIONAL_OCR_TIMEOUT_SEC
    )
    found = await read_pages(processor, material, content, pages)
    if not found.sections and pages == requested:
        raise no_text_error()

    # Hỏi lại trước khi gọi LLM: parser bỏ qua lỗi OCR ở trang đã đủ chữ, kể cả ReadingStopped.
    await _touch(material_id, run_id)
    sections = await MaterialIndexer().describe_sections(found.sections)
    images = await store_images(material.user_id, material_id, found.images)

    async with AsyncSessionLocal() as db:
        material = await db.scalar(
            select(LearningMaterial).where(is_active(material_id, run_id)).with_for_update()
        )
        if material is None:
            raise ReadingStopped
        await append_pages(
            db, material, pages=pages, sections=sections, ocr_used=found.ocr_used, images=images
        )
        finish(material, pages)
        await db.commit()


async def index_material_job(ctx: dict[str, Any], material_id: str, run_id: str) -> str:
    """Lỗi hoặc quá giờ thì đặt failed, giữ các trang đã OCR để lần sau không trả tiền lại.

    Worker tắt chủ động thì xóa dấu đã bắt đầu để lần đọc về hàng đợi tính như chưa chạy, rồi để
    CancelledError bay ra ngoài cho ARQ chạy lại. Worker chết đột ngột thì reaper đặt failed.
    """
    deadline = asyncio.timeout(INDEX_TIMEOUT_SEC)
    try:
        async with deadline:
            await _read(UUID(material_id), UUID(run_id))
    except ReadingStopped:
        logger.info("Reading %s of material %s was stopped", run_id, material_id)
        return "stopped"
    except asyncio.CancelledError:
        try:
            await _touch(UUID(material_id), UUID(run_id), indexing_started_at=None)
        except ReadingStopped:
            pass
        except DB_ERRORS:
            logger.warning(
                "Could not reset indexing_started_at for material %s", material_id, exc_info=True
            )
        raise
    except Exception as error:
        if deadline.expired():
            reason = "Đọc tài liệu quá lâu."
        elif (
            isinstance(error, HTTPException)
            and error.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        ):
            reason = str(error.detail)  # lỗi do file, câu báo viết cho giáo viên
        else:
            reason = "Hệ thống gặp lỗi khi đọc tài liệu."
        async with AsyncSessionLocal() as db:
            await fail(db, material_id=UUID(material_id), run_id=UUID(run_id), reason=reason)
        raise
    return "completed"
