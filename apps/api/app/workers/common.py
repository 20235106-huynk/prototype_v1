"""Phần dùng chung cho các loại lần chạy."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.redis import publish_lecture_event
from app.domains.lectures.models import LectureJob, LectureJobStatus
from app.domains.lectures.runs import FINISHED_STATUSES, refund_failed_run
from app.domains.lectures.schemas import RenderOptions

logger = logging.getLogger(__name__)

# Số yêu cầu Runpod chạy song song tối đa trong một lần chạy, để bộ 20 slide không chiếm hết worker.
MAX_MEDIA_CONCURRENCY = 3

# Thời gian tối đa của một lần chạy. Phải ngắn hơn job_timeout của ARQ (workers/settings.py).
RUN_TIMEOUT_SEC = 1800

RunFunction = Callable[[dict[str, Any], str], Awaitable[str]]


def lecture_run(run: RunFunction) -> RunFunction:
    """Gắn cho mọi hàm run_<kind>: chạy lỗi hoặc quá giờ thì đặt job failed và hoàn tiền.

    Worker tắt chủ động thì CancelledError bay thẳng ra ngoài, không hoàn, để ARQ chạy lại. ARQ
    cũng báo quá giờ bằng CancelledError nên không phân biệt được; vì vậy tự đặt thời hạn ở đây.
    """

    @wraps(run)
    async def wrapper(ctx: dict[str, Any], job_id: str) -> str:
        async with AsyncSessionLocal() as db:
            status = await db.scalar(select(LectureJob.status).where(LectureJob.id == UUID(job_id)))
        if status is None or status in FINISHED_STATUSES:
            # Ví dụ: đã hoàn tiền vì tưởng không vào được hàng đợi. Chạy tiếp là làm miễn phí.
            logger.warning("Skipping run %s: status is %s", job_id, status)
            return "skipped"

        deadline = asyncio.timeout(RUN_TIMEOUT_SEC)
        try:
            async with deadline:
                return await run(ctx, job_id)
        except Exception:
            reason = "Quá thời gian xử lý." if deadline.expired() else "Hệ thống gặp lỗi khi xử lý."
            async with AsyncSessionLocal() as db:
                await refund_failed_run(db, job_id=UUID(job_id), reason=reason)
            raise

    return wrapper


# TODO(PR-CORE-05): Mỗi chặng phải làm mới job.updated_at để job dài không bị thu hồi nhầm.
async def update_progress(
    db: AsyncSession,
    job: LectureJob,
    status: LectureJobStatus,
    progress: int,
    message: str,
) -> None:
    """Lưu tiến độ của lần chạy và báo cho web qua kênh của bài giảng."""
    # TODO(PR-FLOW-11): Trước mỗi chặng, đọc lại trạng thái; đã cancelled thì dừng.
    job.status = status
    job.progress = progress
    await db.commit()
    await publish_lecture_event(
        str(job.lecture_id),
        "progress",
        {
            "job_id": str(job.id),
            "kind": job.kind.value,
            "status": status.value,
            "progress": progress,
            "message": message,
        },
    )


def parse_render_options(raw: dict[str, Any] | None) -> RenderOptions:
    """Tùy chọn trình bày đã lưu; thiếu hoặc hỏng thì dùng mặc định."""
    if not raw:
        return RenderOptions()
    try:
        return RenderOptions.model_validate(raw)
    except Exception:
        return RenderOptions()
