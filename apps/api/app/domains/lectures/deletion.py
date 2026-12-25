"""Xóa bài giảng khỏi DB. File được dọn sau khi commit (app/domains/cleanup.py)."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.lectures.models import Lecture, LectureJob
from app.domains.lectures.pricing import keep_quota_of_deleted_runs
from app.domains.lectures.runs import FINISHED_STATUSES, conflict

LOCK_NOT_AVAILABLE = "55P03"  # mã lỗi của PostgreSQL khi NOWAIT gặp dòng đang bị khóa


async def delete_lecture(db: AsyncSession, *, lecture_id: UUID, user_id: UUID) -> None:
    """Xóa bài cùng các lần chạy. Hàm này commit `db`. Đang có lần chạy hoặc đang được sửa thì 409.

    Khóa dòng user trước, giống start_run, nên không có lần chạy nào mở ra giữa lúc kiểm tra và xóa.
    Sổ cái credit giữ nguyên: khóa ngoại tự bỏ liên kết tới lần chạy đã xóa.
    """
    user = await db.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    runs = await _lock_runs_and_lectures(db, lecture_id)
    if any(run.status not in FINISHED_STATUSES for run in runs):
        raise conflict("run_active", "Bài đang có lần chạy AI. Hãy dừng hoặc chờ xong rồi xóa.")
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


async def _lock_runs_and_lectures(db: AsyncSession, lecture_id: UUID) -> list[LectureJob]:
    """Khóa mọi dòng mà lệnh xóa đụng tới, không chờ. Trả các lần chạy của bài.

    Bài nhân bản cũng bị đụng tới, vì khóa ngoại xóa source_lecture_id của nó. cancel_run và
    finish_run khóa lần chạy, bài rồi mới tới user để hoàn tiền, ngược với ở đây. Chờ chúng thì
    hai bên kẹt nhau, nên coi như bài đang bận.
    """
    try:
        rows = await db.scalars(
            select(LectureJob)
            .where(LectureJob.lecture_id == lecture_id)
            .with_for_update(nowait=True)
            .execution_options(populate_existing=True)
        )
        await db.execute(
            select(Lecture.id)
            .where(or_(Lecture.id == lecture_id, Lecture.source_lecture_id == lecture_id))
            .with_for_update(nowait=True)
        )
        return list(rows)
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) == LOCK_NOT_AVAILABLE:
            raise conflict(
                "run_active",
                "Bài này hoặc bản sao của nó đang được cập nhật. Hãy thử lại sau ít giây.",
            ) from error
        raise
