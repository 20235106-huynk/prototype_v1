"""Thời gian dự kiến của một lần chạy, lấy từ các lần chạy cùng loại đã xong gần đây."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.lectures.models import LectureJob, LectureJobStatus, RunKind

# Ít mẫu hơn mức này thì một lần chạy lạ (quá nhanh, quá chậm) dễ làm con số sai hẳn.
MIN_SAMPLES = 5
# Chỉ lấy các lần gần đây, vì đổi model hay máy chủ thì thời gian cũ không còn đúng.
RECENT_SAMPLES = 20


async def typical_run_seconds(db: AsyncSession, kind: RunKind) -> int | None:
    """Trung vị thời gian từ lúc bấm tới lúc xong (gồm cả lúc chờ trong hàng đợi).

    Tính trên mọi tài khoản. Tạo nhanh (đề xuất dàn ý rồi soạn slide) cũng là lần chạy slides,
    nên dùng chung một trung vị với soạn slide từ dàn ý đã duyệt. Chưa đủ MIN_SAMPLES lần thì trả None để web không đoán.
    """
    # updated_at của lần chạy đã xong là lúc finish_run đặt completed.
    recent = (
        select((LectureJob.updated_at - LectureJob.created_at).label("duration"))
        .where(LectureJob.kind == kind, LectureJob.status == LectureJobStatus.COMPLETED)
        .order_by(LectureJob.updated_at.desc())
        .limit(RECENT_SAMPLES)
        .subquery()
    )
    seconds = func.extract("epoch", recent.c.duration)
    count, median = (
        await db.execute(select(func.count(), func.percentile_cont(0.5).within_group(seconds)))
    ).one()
    return round(median) if count >= MIN_SAMPLES else None
