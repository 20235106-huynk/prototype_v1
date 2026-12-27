"""Quy tắc chung cho mọi lệnh sửa bài giảng."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.domains.lectures.models import Lecture, RunKind
from app.domains.lectures.packs import SubjectPack, find_subject_pack
from app.domains.lectures.runs import FINISHED_STATUSES, conflict
from app.domains.lectures.schemas import ConflictDetail
from app.domains.materials.models import LearningMaterial

# Lần chạy loại này sẽ ghi đè dàn ý hoặc slide nên khóa toàn bộ việc sửa.
CONTENT_WRITERS = frozenset({RunKind.OUTLINE, RunKind.SLIDES})
# Lần chạy loại này chỉ ghi vào các slide trong target_slide_ids.
SLIDE_WRITERS = frozenset({RunKind.IMAGE, RunKind.SLIDE_REWRITE})


async def lock_for_edit(
    db: AsyncSession, lecture_id: UUID, *, content_version: int | None
) -> Lecture:
    """Khóa dòng bài giảng để sửa. Người gọi tự tăng content_version rồi commit.

    content_version = None thì không so phiên bản.
    """
    lecture = await db.scalar(
        select(Lecture)
        .where(Lecture.id == lecture_id)
        # Nạp jobs sau khi có khóa, để thấy lần chạy vừa được tạo trong lúc chờ.
        .options(selectinload(Lecture.jobs))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if lecture is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bài giảng."
        )
    if any(j.kind in CONTENT_WRITERS and j.status not in FINISHED_STATUSES for j in lecture.jobs):
        raise conflict("content_locked", "AI đang ghi nội dung bài này, chờ xong rồi hãy lưu.")
    if content_version is not None and content_version != lecture.content_version:
        raise conflict(
            "version_conflict", "Bài giảng đã được sửa ở nơi khác. Hãy tải lại trước khi lưu."
        )
    return lecture


def ensure_slides_unlocked(lecture: Lecture, slide_ids: set[str]) -> None:
    """409 nếu AI đang làm trên một trong các slide này. `lecture` lấy từ lock_for_edit."""
    busy = {
        slide_id
        for job in lecture.jobs
        if job.kind in SLIDE_WRITERS and job.status not in FINISHED_STATUSES
        for slide_id in job.target_slide_ids or []
    }
    if locked := sorted(busy & slide_ids):
        detail = ConflictDetail(
            code="content_locked",
            message="AI đang làm trên slide này, chờ xong rồi hãy sửa.",
            slide_ids=locked,
        )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail.model_dump())


def invalid(message: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=message)


async def get_own_material(db: AsyncSession, material_id: UUID, user_id: UUID) -> LearningMaterial:
    """Lấy tài liệu để gắn vào bài, và giữ nó tới lúc commit để không bị xóa giữa chừng."""
    material = await db.scalar(
        select(LearningMaterial)
        .where(LearningMaterial.id == material_id, LearningMaterial.user_id == user_id)
        .with_for_update(read=True, key_share=True)
        .execution_options(populate_existing=True)
    )
    if material is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy học liệu."
        )
    return material


async def require_pack(db: AsyncSession, pack_id: str, user_id: UUID) -> SubjectPack:
    """Không âm thầm rơi về gói general như resolve_subject_pack."""
    pack = await find_subject_pack(db, pack_id, user_id)
    if pack is None:
        raise invalid("Không tìm thấy gói môn học này.")
    return pack


def check_page_range(
    material: LearningMaterial | None, start: int | None, end: int | None
) -> None:
    """Khoảng trang của bài. Chưa đọc các trang đó vẫn được, đọc sau cũng kịp."""
    if start is None and end is None:
        return
    if start is None or end is None:
        raise invalid("Cần chọn cả trang đầu và trang cuối.")
    if start > end:
        raise invalid("Trang đầu phải đứng trước trang cuối.")
    # DOCX, TXT, MD không chia trang: page_count = 1 và không ghi trang đã đọc.
    if material is None or not (material.page_count > 1 or material.pages_read):
        raise invalid("Chỉ chọn được khoảng trang khi bài có tài liệu chia trang.")
    if end > material.page_count:
        raise invalid(f"Tài liệu chỉ có {material.page_count} trang.")
    if end - start + 1 > settings.OCR_MAX_PAGES:
        raise invalid(f"Mỗi bài chọn tối đa {settings.OCR_MAX_PAGES} trang.")
