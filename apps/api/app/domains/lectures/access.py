"""Lấy bài giảng theo ID và kiểm tra quyền. Người không có quyền nhận 404 như bài không tồn tại.

Xem: chủ bài hoặc Admin. Sửa: chỉ chủ bài.
"""

from uuid import UUID, uuid5

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.domains.auth.deps import get_current_user, get_current_user_sse
from app.domains.auth.models import User, UserRole
from app.domains.lectures.models import Lecture


async def _load_lecture(
    db: AsyncSession, lecture_id: UUID, user: User, *, admin_allowed: bool
) -> Lecture:
    lecture = await db.get(Lecture, lecture_id, options=[selectinload(Lecture.jobs)])
    admin_view = admin_allowed and user.role == UserRole.ADMIN
    if lecture is not None and (lecture.user_id == user.id or admin_view):
        await _give_slide_ids(db, lecture)
        return lecture
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bài giảng.")


async def _give_slide_ids(db: AsyncSession, lecture: Lecture) -> None:
    """Bộ slide cũ thiếu slide_id thì cấp và lưu ngay, để mọi lần đọc ra cùng một mã."""
    if all(slide.get("slide_id") for slide in (lecture.deck_json or {}).get("slides", [])):
        return
    # Khóa và đọc lại để không ghi đè bộ slide vừa được lần chạy khác lưu.
    await db.refresh(lecture, ["deck_json"], with_for_update=True)
    slides = [
        slide if slide.get("slide_id") else slide | {"slide_id": str(uuid5(lecture.id, str(i)))}
        for i, slide in enumerate(lecture.deck_json["slides"])
    ]
    lecture.deck_json = lecture.deck_json | {"slides": slides}
    await db.commit()


async def get_viewable_lecture(
    lecture_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Lecture:
    return await _load_lecture(db, lecture_id, current_user, admin_allowed=True)


async def get_owned_lecture(
    lecture_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Lecture:
    return await _load_lecture(db, lecture_id, current_user, admin_allowed=False)


async def get_viewable_lecture_sse(
    lecture_id: UUID,
    current_user: User = Depends(get_current_user_sse),
    db: AsyncSession = Depends(get_db),
) -> Lecture:
    """Như get_viewable_lecture, nhưng nhận cả token trên URL (EventSource)."""
    return await _load_lecture(db, lecture_id, current_user, admin_allowed=True)
