"""Phần dùng chung cho các loại lần chạy."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import publish_lecture_event
from app.domains.lectures.models import LectureJob, LectureJobStatus
from app.domains.lectures.schemas import RenderOptions

# Số yêu cầu Runpod chạy song song tối đa trong một lần chạy, để bộ 20 slide không chiếm hết worker.
MAX_MEDIA_CONCURRENCY = 3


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
