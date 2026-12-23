"""Lần chạy `outline`: AI đề xuất dàn ý."""

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus, LectureStatus
from app.domains.lectures.source import outline_source_hash
from app.workers.common import finish_run, lecture_run, run_event_publisher, update_progress


@lecture_run
async def run_outline(ctx: dict[str, Any], job_id: str) -> str:
    """Đề xuất dàn ý. Chỉ ghi vào bài khi cả lần chạy thành công, nên chạy lại vẫn an toàn."""
    async with AsyncSessionLocal() as db:
        job = await db.get_one(LectureJob, UUID(job_id))
        lecture = await db.get_one(Lecture, job.lecture_id)
        # Hash của đúng thông tin đã đưa cho AI.
        source_hash = outline_source_hash(lecture)
        await update_progress(db, job, LectureJobStatus.ANALYZING, 10, "Đang đọc học liệu...")
        await update_progress(db, job, LectureJobStatus.PLANNING, 30, "Đang đề xuất dàn ý...")
        sections, trace = await LectureComposer().propose_outline(
            db=db, lecture=lecture, on_event=run_event_publisher(lecture.id, job.id)
        )

    async def save(_: AsyncSession, job: LectureJob, lecture: Lecture) -> None:
        lecture.outline_json = [section.model_dump() for section in sections]
        lecture.outline_source_hash = source_hash
        if lecture.status == LectureStatus.DRAFT:
            lecture.status = LectureStatus.OUTLINE_READY
        job.agent_trace = trace

    return "completed" if await finish_run(UUID(job_id), save) else "skipped"
