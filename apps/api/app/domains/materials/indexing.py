"""Đọc tài liệu ở chế độ nền: mở lần đọc, theo dõi tiến độ, kết thúc.

Lần đọc cần OCR nhiều trang thì route gọi `begin` rồi `enqueue`; worker làm phần còn lại
(app/workers/materials.py). Mỗi tài liệu chỉ có một lần đọc nền, nhận biết bằng indexing_run_id.
"""

import logging
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import ColumnElement, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.redis import get_arq_pool
from app.domains.materials.models import IndexingStatus, LearningMaterial
from app.domains.materials.ocr import OCRService
from app.domains.materials.schemas import IndexingProgress

logger = logging.getLogger(__name__)

# OCR một trang mất vài giây, chờ nhiều hơn mức này thì trình duyệt hay proxy có thể ngắt.
MAX_SYNC_OCR_PAGES = 3


def max_sync_ocr_pages() -> int:
    """Số trang được OCR ngay trong request. Máy GPU có thể đang ngủ thì trang nào cũng đọc nền."""
    return 0 if settings.ocr_starts_cold else MAX_SYNC_OCR_PAGES


def page_label(page: int) -> str:
    """Nhãn DocumentProcessor đặt cho trang khi gọi OCR, cũng là khóa trong ocr_draft."""
    return f"Page {page}"


def queue_job_id(run_id: uuid.UUID) -> str:
    """Mã trong hàng đợi ARQ. Theo lần đọc, vì ARQ không nhận lại mã vừa chạy xong."""
    return f"material:{run_id}"


def is_active(material_id: uuid.UUID, run_id: uuid.UUID | None) -> ColumnElement[bool]:
    """Điều kiện: đúng lần đọc này và nó chưa kết thúc."""
    return (
        (LearningMaterial.id == material_id)
        & (LearningMaterial.indexing_run_id == run_id)
        & (LearningMaterial.indexing_status == IndexingStatus.PROCESSING)
    )


class DraftOCR(OCRService):
    """OCR bỏ qua trang đã có trong bản nháp, và báo lại từng trang vừa đọc xong."""

    def __init__(
        self,
        draft: dict[str, str],
        on_page: Callable[[str, str], Awaitable[None]] | None = None,
    ) -> None:
        super().__init__()
        self._draft = draft
        self._on_page = on_page

    async def extract_markdown_from_image(
        self, *, image_bytes: bytes, mime_type: str = "image/png", page_label: str = "Page 1"
    ) -> str:
        if page_label in self._draft:
            return self._draft[page_label]
        markdown = await super().extract_markdown_from_image(
            image_bytes=image_bytes, mime_type=mime_type, page_label=page_label
        )
        if self._on_page:
            await self._on_page(page_label, markdown)
        return markdown


def begin(
    material: LearningMaterial, *, page_start: int, page_end: int, ocr_pages: list[int]
) -> None:
    """Mở một lần đọc nền. Bên gọi đang khóa dòng (hoặc dòng mới), commit rồi gọi `enqueue`."""
    material.indexing_status = IndexingStatus.PROCESSING
    material.indexing_error = None
    material.indexing_run_id = uuid.uuid4()
    material.indexing_request = {
        "page_start": page_start,
        "page_end": page_end,
        "ocr_pages": ocr_pages,
    }
    material.indexing_started_at = None
    material.indexing_updated_at = datetime.now(UTC)


async def enqueue(db: AsyncSession, material: LearningMaterial) -> None:
    """Đưa vào hàng đợi. Không vào được thì đặt failed: file đã lưu, giáo viên chỉ cần đọc lại."""
    run_id = material.indexing_run_id
    try:
        pool = await get_arq_pool()
        await pool.enqueue_job(
            "index_material_job", str(material.id), str(run_id), _job_id=queue_job_id(run_id)
        )
    except Exception:
        logger.exception("Could not enqueue reading of material %s", material.id)
        await fail(
            db, material_id=material.id, run_id=run_id, reason="Hệ thống đang bận, chưa đọc được."
        )
        await db.refresh(material)


async def fail(
    db: AsyncSession,
    *,
    material_id: uuid.UUID,
    run_id: uuid.UUID,
    reason: str,
    stale_before: datetime | None = None,
) -> bool:
    """Đặt failed nếu lần đọc này còn chạy, giữ ocr_draft cho lần sau. Hàm này commit `db`.

    Có `stale_before` thì chỉ thu hồi khi indexing_updated_at vẫn cũ hơn mốc đó.
    """
    condition = is_active(material_id, run_id)
    if stale_before is not None:
        condition &= LearningMaterial.indexing_updated_at < stale_before
    failed = await db.scalar(
        update(LearningMaterial)
        .where(condition)
        .values(indexing_status=IndexingStatus.FAILED, indexing_error=reason)
        .returning(LearningMaterial.id)
        .execution_options(synchronize_session=False)
    )
    await db.commit()
    return failed is not None


def finish(material: LearningMaterial, pages: set[int]) -> None:
    """Đặt ready sau khi các trang `pages` đã vào tài liệu. Bên gọi đang khóa dòng và commit."""
    material.indexing_status = IndexingStatus.READY
    material.indexing_error = None
    material.indexing_request = None
    done = {page_label(page) for page in pages}
    material.ocr_draft = {k: v for k, v in material.ocr_draft.items() if k not in done}


def progress(material: LearningMaterial) -> IndexingProgress | None:
    request: dict[str, Any] | None = material.indexing_request
    if material.indexing_status == IndexingStatus.READY or request is None:
        return None
    ocr_pages = request["ocr_pages"]
    return IndexingProgress(
        page_start=request["page_start"],
        page_end=request["page_end"],
        ocr_done=sum(page_label(page) in material.ocr_draft for page in ocr_pages),
        ocr_total=len(ocr_pages),
    )
