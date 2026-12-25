"""Xóa bài giảng khỏi DB. File được dọn sau khi commit (app/domains/cleanup.py)."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.lectures.models import Lecture, LectureJob
from app.domains.lectures.pricing import keep_quota_of_deleted_runs
from app.domains.lectures.runs import FINISHED_STATUSES, conflict

LOCK_NOT_AVAILABLE = "55P03"  # mã lỗi của PostgreSQL khi NOWAIT gặp dòng đang bị khóa


async def delete_lecture(db: AsyncSession, *, lecture_id: UUID, user_id: UUID) -> None:
    """Xóa bài cùng các lần chạy. Hàm này commit `db`. Đang có lần chạy thì 409.

    Khóa dòng user trước, giống start_run, nên không có lần chạy nào mở ra giữa lúc kiểm tra và xóa.
    Sổ cái credit giữ nguyên: khóa ngoại tự bỏ liên kết tới lần chạy đã xóa.
    """
    user = await db.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    runs = await _lock_runs(db, lecture_id)
    if any(run.status not in FINISHED_STATUSES for run in runs):
        raise _busy()
    keep_quota_of_deleted_runs(user, runs)
    await db.flush()
    deleted = await db.scalar(
        delete(Lecture).where(Lecture.id == lecture_id).returning(Lecture.id)
    )
    if deleted is None:
        # Vừa bị xóa ở tab khác.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bài giảng."
        )
    await db.commit()


def _busy() -> HTTPException:
    return conflict("run_active", "Bài đang có lần chạy AI. Hãy dừng hoặc chờ xong rồi xóa.")


async def _lock_runs(db: AsyncSession, lecture_id: UUID) -> list[LectureJob]:
    """Khóa các lần chạy mà không chờ.

    cancel_run khóa lần chạy trước rồi mới khóa user để hoàn tiền, ngược với ở đây. Chờ nó thì hai
    bên kẹt nhau, nên coi như bài đang bận.
    """
    try:
        rows = await db.scalars(
            select(LectureJob)
            .where(LectureJob.lecture_id == lecture_id)
            .with_for_update(nowait=True)
            .execution_options(populate_existing=True)
        )
        return list(rows)
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) == LOCK_NOT_AVAILABLE:
            raise _busy() from error
        raise
