"""Thu hồi các lần chạy bị treo vì worker chết đột ngột (SIGKILL, hết RAM, sập máy chủ)."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from arq.connections import ArqRedis
from arq.constants import default_queue_name, in_progress_key_prefix
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.domains.curricula import service as curricula
from app.domains.curricula.models import Curriculum, CurriculumStatus
from app.domains.lectures.models import LectureJob
from app.domains.lectures.runs import FINISHED_STATUSES, queue_job_id, refund_failed_run

logger = logging.getLogger(__name__)

# Lần chạy còn sống làm mới updated_at mỗi 15 giây (_heartbeat trong common.py), nên im lặng lâu như
# vậy là worker đã chết. Phải ngắn hơn job_timeout, nếu không ARQ luôn chạy lại job trước khi kịp thu hồi.
STALE_AFTER = timedelta(minutes=25)


async def _is_waiting_in_queue(redis: ArqRedis, queue_id: str) -> bool:
    """Job còn trong hàng đợi và chưa worker nào nhận.

    Khóa in-progress không cho biết worker còn sống: worker bị SIGKILL thì khóa vẫn còn cho tới
    hết job_timeout. Nó chỉ dùng để phân biệt job đang chờ với job đã có worker nhận.
    """
    if await redis.zscore(default_queue_name, queue_id) is None:
        return False
    return not await redis.exists(in_progress_key_prefix + queue_id)


async def reap_stale_jobs(ctx: dict[str, Any]) -> int:
    """Đặt failed và hoàn tiền cho việc bị treo. Trả về số việc đã thu hồi."""
    stale_before = datetime.now(UTC) - STALE_AFTER
    async with AsyncSessionLocal() as db:
        query = select(LectureJob.id).where(
            LectureJob.status.not_in(FINISHED_STATUSES), LectureJob.updated_at < stale_before
        )
        stale_ids = (await db.scalars(query)).all()

    reaped = 0
    for job_id in stale_ids:
        try:
            if await _is_waiting_in_queue(ctx["redis"], queue_job_id(job_id)):
                continue
            async with AsyncSessionLocal() as db:
                if await refund_failed_run(
                    db,
                    job_id=job_id,
                    reason="Máy chủ dừng đột ngột khi đang xử lý.",
                    stale_before=stale_before,
                ):
                    reaped += 1
                    logger.warning("Reaped stale run %s", job_id)
        except Exception:
            # Một lần chạy lỗi không được chặn các lần còn lại; lượt quét sau sẽ thử lại.
            logger.exception("Could not reap run %s", job_id)
    return reaped + await reap_stale_curricula(ctx)


async def reap_stale_curricula(ctx: dict[str, Any]) -> int:
    """Như trên, cho bảng chương trình kẹt ở extracting."""
    stale_before = datetime.now(UTC) - STALE_AFTER
    async with AsyncSessionLocal() as db:
        query = select(Curriculum.id).where(
            Curriculum.status == CurriculumStatus.EXTRACTING, Curriculum.updated_at < stale_before
        )
        stale_ids = (await db.scalars(query)).all()

    reaped = 0
    for curriculum_id in stale_ids:
        try:
            if await _is_waiting_in_queue(ctx["redis"], curricula.queue_job_id(curriculum_id)):
                continue
            async with AsyncSessionLocal() as db:
                if await curricula.fail_extraction(
                    db,
                    curriculum_id=curriculum_id,
                    reason="Máy chủ dừng đột ngột khi đang xử lý.",
                    stale_before=stale_before,
                ):
                    reaped += 1
                    logger.warning("Reaped stale curriculum %s", curriculum_id)
        except Exception:
            logger.exception("Could not reap curriculum %s", curriculum_id)
    return reaped
