"""Phần dùng chung cho các loại lần chạy."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Coroutine, Iterable
from datetime import UTC, datetime
from functools import wraps
from typing import Any
from uuid import UUID

import asyncpg
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.redis import publish_lecture_event
from app.core.temporary_errors import is_temporary
from app.domains.lectures.composer import EventCallback
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus
from app.domains.lectures.runs import FINISHED_STATUSES, refund_failed_run
from app.domains.lectures.schemas import RenderOptions

logger = logging.getLogger(__name__)

# Số yêu cầu GPU chạy song song tối đa trong một lần chạy, để bộ 20 slide không chiếm hết worker.
MAX_MEDIA_CONCURRENCY = 3

# Thời gian tối đa của một lần chạy, gồm cả lượt chạy lại vì lỗi tạm thời. Phải ngắn hơn
# job_timeout của ARQ (workers/settings.py).
RUN_TIMEOUT_SEC = 1800
# Video dựng mất khoảng bằng thời lượng của nó, cộng thời gian đọc giọng, nên cần hạn riêng.
VIDEO_RUN_TIMEOUT_SEC = 3600

# Khoảng cách giữa hai lần báo lần chạy còn sống, cũng là độ trễ tối đa để một lần chạy đang chờ
# LLM nhận ra mình đã bị dừng.
HEARTBEAT_SEC = 15

# Chờ trước khi chạy lại vì lỗi tạm thời, để dịch vụ kịp hồi.
RETRY_DELAY_SEC = 10

# Lượt đầu lỗi muộn hơn mốc này thì không chạy lại: lượt sau dễ hết giờ, giáo viên chờ lâu hơn mà
# mất cả phần lượt đầu đã làm được (ví dụ các hình đã vẽ xong).
RETRY_BEFORE_SEC = RUN_TIMEOUT_SEC / 2

# DB chớp. SQLAlchemy bọc lỗi asyncpg, kể cả lúc mở kết nối, trừ hai trường hợp nên phải kể riêng:
# lỗi mạng (OSError) và lỗi asyncpg ở bước cài codec ngay sau khi kết nối.
DB_ERRORS = (SQLAlchemyError, asyncpg.PostgresError, asyncpg.InterfaceError, OSError)

RunFunction = Callable[[dict[str, Any], str], Awaitable[str]]


class RunStopped(Exception):
    """Lần chạy đã bị dừng hoặc thu hồi: bỏ phần việc còn lại, tiền đã được xử lý ở nơi khác."""


async def _touch_run(job_id: UUID) -> bool:
    """Làm mới updated_at. Trả False nếu lần chạy không còn hoạt động."""
    async with AsyncSessionLocal() as db:
        touched = await db.scalar(
            update(LectureJob)
            .where(LectureJob.id == job_id, LectureJob.status.not_in(FINISHED_STATUSES))
            .values(updated_at=datetime.now(UTC))
            .returning(LectureJob.id)
        )
        await db.commit()
    return touched is not None


async def _is_completed(job_id: UUID) -> bool:
    async with AsyncSessionLocal() as db:
        status = await db.scalar(select(LectureJob.status).where(LectureJob.id == job_id))
    return status == LectureJobStatus.COMPLETED


async def _heartbeat(job_id: UUID, stop: asyncio.Timeout) -> None:
    """Báo lần chạy còn sống, để reap_stale_jobs không thu hồi nhầm một chặng kéo dài.

    Lần chạy bị dừng hoặc thu hồi thì cho `stop` hết hạn ngay để hủy phần việc đang chờ.
    """
    while True:
        await asyncio.sleep(HEARTBEAT_SEC)
        try:
            if await _touch_run(job_id):
                continue
            # completed là do chính lần chạy này đặt, nó còn phải báo cho web.
            if not await _is_completed(job_id):
                stop.reschedule(asyncio.get_running_loop().time())
            return
        except Exception:
            logger.warning("Heartbeat failed for run %s", job_id, exc_info=True)


def can_retry(ctx: dict[str, Any], job: LectureJob, error: Exception) -> bool:
    """Lỗi tạm thời, còn đủ giờ, và lần chạy chưa dùng lượt chạy lại duy nhất của nó."""
    in_time = asyncio.get_running_loop().time() < ctx["retry_before"]
    return in_time and is_temporary(error) and not (job.run_input or {}).get("retried")


async def _prepare_retry(ctx: dict[str, Any], job_id: UUID, error: Exception) -> bool:
    """Dùng lượt chạy lại của lần chạy. Trả False nếu không được chạy lại.

    Ghi trước khi chờ, để worker chết lúc nào thì cũng không có lượt thứ ba vì lỗi tạm thời.
    Trạng thái về queued vì lượt đầu lỗi do hệ thống: giáo viên bấm Dừng lúc chờ thì được hoàn đủ.
    """
    if not is_temporary(error):
        return False
    async with AsyncSessionLocal() as db:
        job = await db.scalar(select(LectureJob).where(LectureJob.id == job_id).with_for_update())
        if job is None or job.status in FINISHED_STATUSES:
            raise RunStopped
        if not can_retry(ctx, job, error):
            return False
        job.run_input = (job.run_input or {}) | {"retried": True}
        job.status = LectureJobStatus.QUEUED
        await db.commit()
    await _publish_progress(
        job, job.status, job.progress, "Dịch vụ AI đang bận, sẽ tự thử lại sau ít giây..."
    )
    return True


async def _run_with_one_retry(run: RunFunction, ctx: dict[str, Any], job_id: str) -> str:
    """Gặp lỗi tạm thời thì chờ rồi chạy lại đúng một lần; phần đã lưu được hàm `run` dùng tiếp."""
    try:
        return await run(ctx, job_id)
    except Exception as error:
        # Đang bị hủy (quá giờ, bị dừng, worker tắt) mà một việc con kịp báo lỗi thì không chạy lại.
        if asyncio.current_task().cancelling():
            raise
        if not await _prepare_retry(ctx, UUID(job_id), error):
            raise
        logger.warning("Run %s hit a temporary error, retrying once", job_id, exc_info=True)
    await asyncio.sleep(RETRY_DELAY_SEC)
    if not await _touch_run(UUID(job_id)):
        raise RunStopped
    return await run(ctx, job_id)


def lecture_run(run: RunFunction, *, timeout_sec: float | None = None) -> RunFunction:
    """Gắn cho mọi hàm run_<kind>: chạy lỗi hoặc quá giờ thì đặt job failed và hoàn tiền.

    Lỗi tạm thời thì tự chạy lại một lần trước, cả hai lượt chung một thời hạn: `timeout_sec`, để
    trống là RUN_TIMEOUT_SEC.

    Lần chạy bị dừng giữa chừng thì trả "stopped", không hoàn thêm.

    Worker tắt chủ động thì CancelledError bay thẳng ra ngoài, không hoàn, để ARQ chạy lại. ARQ
    cũng báo quá giờ bằng CancelledError nên không phân biệt được; vì vậy tự đặt thời hạn ở đây.
    """

    @wraps(run)
    async def wrapper(ctx: dict[str, Any], job_id: str) -> str:
        if not await _touch_run(UUID(job_id)):
            # Ví dụ: đã bị thu hồi và hoàn tiền. Chạy tiếp là làm miễn phí.
            logger.warning("Skipping run %s: it is no longer active", job_id)
            return "skipped"

        # Hai thời hạn riêng để phân biệt bị dừng, quá giờ và worker tắt.
        stop = asyncio.timeout(None)
        deadline = asyncio.timeout(timeout_sec or RUN_TIMEOUT_SEC)
        ctx = ctx | {"retry_before": asyncio.get_running_loop().time() + RETRY_BEFORE_SEC}
        try:
            async with stop, deadline:
                heartbeat = asyncio.create_task(_heartbeat(UUID(job_id), stop))
                try:
                    return await _run_with_one_retry(run, ctx, job_id)
                finally:
                    heartbeat.cancel()
        except Exception as error:
            if stop.expired() or isinstance(error, RunStopped):
                logger.info("Run %s was stopped", job_id)
                return "stopped"
            reason = "Quá thời gian xử lý." if deadline.expired() else "Hệ thống gặp lỗi khi xử lý."
            async with AsyncSessionLocal() as db:
                await refund_failed_run(db, job_id=UUID(job_id), reason=reason)
            raise

    return wrapper


async def run_all[T](jobs: Iterable[Coroutine[Any, Any, T]]) -> list[T]:
    """Như asyncio.gather, nhưng một việc lỗi thì hủy các việc còn lại rồi mới ném lỗi đó."""
    try:
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(job) for job in jobs]
    except ExceptionGroup as errors:
        # Bỏ lớp bọc để lecture_run nhận ra RunStopped.
        raise errors.exceptions[0] from errors
    return [task.result() for task in tasks]


async def update_progress(
    db: AsyncSession,
    job: LectureJob,
    status: LectureJobStatus,
    progress: int,
    message: str,
) -> None:
    """Lưu tiến độ của lần chạy và báo cho web qua kênh của bài giảng.

    Lần chạy không còn hoạt động thì ném RunStopped, nên gọi trước mỗi chặng tốn tiền.
    """
    # Có điều kiện để không hồi sinh lần chạy đã dừng hoặc đã hoàn tiền. Luôn đặt updated_at,
    # vì trạng thái và tiến độ có thể không đổi.
    saved = await db.scalar(
        update(LectureJob)
        .where(LectureJob.id == job.id, LectureJob.status.not_in(FINISHED_STATUSES))
        .values(status=status, progress=progress, updated_at=datetime.now(UTC))
        .returning(LectureJob.id)
    )
    await db.commit()
    if saved is None:
        raise RunStopped
    await _publish_progress(job, status, progress, message)


async def _publish_progress(
    job: LectureJob, status: LectureJobStatus, progress: int, message: str
) -> None:
    await _publish_safely(
        job.lecture_id,
        "progress",
        {
            "job_id": str(job.id),
            "kind": job.kind.value,
            "status": status.value,
            "progress": progress,
            "message": message,
        },
    )


async def save_checkpoint(job_id: UUID, change: Callable[[LectureJob], None]) -> None:
    """Giữ lại phần đã tốn tiền làm xong, để lượt chạy lại không phải làm lại.

    Khóa dòng job nên nhiều việc song song gọi được. Lần chạy đã dừng thì không ghi, ném RunStopped.
    DB lỗi thì chỉ ghi log: thiếu checkpoint chỉ làm lượt chạy lại tốn hơn, không đáng bỏ cả lượt này.
    """
    try:
        async with AsyncSessionLocal() as db:
            job = await db.scalar(
                select(LectureJob).where(LectureJob.id == job_id).with_for_update()
            )
            if job is None or job.status in FINISHED_STATUSES:
                raise RunStopped
            change(job)
            await db.commit()
    except DB_ERRORS:
        logger.warning("Could not save a checkpoint of run %s", job_id, exc_info=True)


async def _publish_safely(lecture_id: UUID, event: str, data: dict[str, Any]) -> None:
    """Sự kiện chỉ để web cập nhật nhanh, nên Redis lỗi không được làm hỏng lần chạy."""
    try:
        await publish_lecture_event(str(lecture_id), event, data)
    except Exception:
        logger.warning("Could not publish %s of lecture %s", event, lecture_id, exc_info=True)


def run_event_publisher(lecture_id: UUID, job_id: UUID) -> EventCallback:
    """Callback chuyển sự kiện của composer lên kênh của bài, kèm job_id."""

    async def on_event(event: str, data: dict[str, Any]) -> None:
        await _publish_safely(lecture_id, event, {"job_id": str(job_id), **data})

    return on_event


ApplyResult = Callable[[AsyncSession, LectureJob, Lecture], Awaitable[None]]


async def finish_run(job_id: UUID, apply: ApplyResult) -> bool:
    """Ghi kết quả của một lần chạy và đặt completed, trong một giao dịch.

    Lần chạy không còn hoạt động (đã bị thu hồi, hoàn tiền) thì không ghi gì và trả False.
    Thứ tự khóa luôn là job → lecture → user để không deadlock.
    """
    async with AsyncSessionLocal() as db:
        job = await db.scalar(select(LectureJob).where(LectureJob.id == job_id).with_for_update())
        if job is None or job.status in FINISHED_STATUSES:
            await db.rollback()
            return False
        lecture = await db.scalar(
            select(Lecture).where(Lecture.id == job.lecture_id).with_for_update()
        )
        await apply(db, job, lecture)
        lecture.content_version += 1
        job.status = LectureJobStatus.COMPLETED
        job.progress = 100
        await db.commit()

    await _publish_safely(
        job.lecture_id,
        "completed",
        {"job_id": str(job.id), "kind": job.kind.value, "status": "completed", "progress": 100},
    )
    return True


def parse_render_options(raw: dict[str, Any] | None) -> RenderOptions:
    """Tùy chọn trình bày đã lưu; thiếu hoặc hỏng thì dùng mặc định."""
    if not raw:
        return RenderOptions()
    try:
        return RenderOptions.model_validate(raw)
    except Exception:
        return RenderOptions()
