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
from app.domains.lectures.models import LectureJob, LectureJobStatus
from app.domains.lectures.runs import FINISHED_STATUSES, queue_job_id, refund_failed_run
from app.domains.materials import indexing
from app.domains.materials.models import IndexingStatus, LearningMaterial

logger = logging.getLogger(__name__)

# Lần chạy còn sống làm mới updated_at mỗi 15 giây (_heartbeat trong common.py), nên im lặng lâu như
# vậy là worker đã chết. Phải ngắn hơn job_timeout, nếu không ARQ luôn chạy lại job trước khi kịp thu hồi.
STALE_AFTER = timedelta(minutes=25)


async def _is_waiting_in_queue(redis: ArqRedis, queue_id: str) -> bool:
    """Job còn trong hàng đợi và chưa worker nào nhận.

    Chỉ hỏi cho việc mà DB ghi là chưa bắt đầu hoặc chờ tự chạy lại (queued). Riêng Redis thì không
    đủ để kết luận: worker bị SIGKILL thì khóa in-progress hết hạn sau job_timeout, từ đó job đã
    chết trông y như đang chờ.
    """
    if await redis.zscore(default_queue_name, queue_id) is None:
        return False
    return not await redis.exists(in_progress_key_prefix + queue_id)


async def reap_stale_jobs(ctx: dict[str, Any]) -> int:
    """Đặt failed và hoàn tiền cho việc bị treo. Trả về số việc đã thu hồi."""
    stale_before = datetime.now(UTC) - STALE_AFTER
    async with AsyncSessionLocal() as db:
        query = select(LectureJob.id, LectureJob.status).where(
            LectureJob.status.not_in(FINISHED_STATUSES), LectureJob.updated_at < stale_before
        )
        stale_runs = (await db.execute(query)).all()

    reaped = 0
    for job_id, status in stale_runs:
        try:
            not_started = status == LectureJobStatus.QUEUED
            if not_started and await _is_waiting_in_queue(ctx["redis"], queue_job_id(job_id)):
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
    return reaped + await reap_stale_curricula(ctx) + await reap_stale_materials(ctx)


async def reap_stale_curricula(ctx: dict[str, Any]) -> int:
    """Như trên, cho bảng chương trình kẹt ở extracting."""
    stale_before = datetime.now(UTC) - STALE_AFTER
    async with AsyncSessionLocal() as db:
        query = select(Curriculum.id, Curriculum.extraction_started_at).where(
            Curriculum.status == CurriculumStatus.EXTRACTING, Curriculum.updated_at < stale_before
        )
        stale_curricula = (await db.execute(query)).all()

    reaped = 0
    for curriculum_id, started_at in stale_curricula:
        try:
            queue_id = curricula.queue_job_id(curriculum_id)
            if started_at is None and await _is_waiting_in_queue(ctx["redis"], queue_id):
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


async def reap_stale_materials(ctx: dict[str, Any]) -> int:
    """Như trên, cho tài liệu kẹt ở processing. Đọc tài liệu miễn phí nên không có gì để hoàn."""
    stale_before = datetime.now(UTC) - STALE_AFTER
    async with AsyncSessionLocal() as db:
        query = select(
            LearningMaterial.id,
            LearningMaterial.indexing_run_id,
            LearningMaterial.indexing_started_at,
        ).where(
            LearningMaterial.indexing_status == IndexingStatus.PROCESSING,
            LearningMaterial.indexing_updated_at < stale_before,
        )
        stale_materials = (await db.execute(query)).all()

    reaped = 0
    for material_id, run_id, started_at in stale_materials:
        try:
            queue_id = indexing.queue_job_id(run_id)
            if started_at is None and await _is_waiting_in_queue(ctx["redis"], queue_id):
                continue
            async with AsyncSessionLocal() as db:
                if await indexing.fail(
                    db,
                    material_id=material_id,
                    run_id=run_id,
                    reason="Máy chủ dừng đột ngột khi đang đọc tài liệu.",
                    stale_before=stale_before,
                ):
                    reaped += 1
                    logger.warning("Reaped stale material %s", material_id)
        except Exception:
            logger.exception("Could not reap material %s", material_id)
    return reaped
