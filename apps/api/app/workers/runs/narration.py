"""Lần chạy `narration`: viết lời đọc cho video."""

import asyncio
import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.temporary_errors import is_temporary
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus
from app.domains.lectures.narration import slides_to_narrate
from app.domains.lectures.source import narration_source_hash
from app.media.slide_spec import SlideDeckSpec, SlideSpec
from app.workers.common import finish_run, lecture_run, run_all, update_progress

logger = logging.getLogger(__name__)


@lecture_run
async def run_narration(ctx: dict[str, Any], job_id: str) -> str:
    """Viết lời đọc cho slide còn thiếu hoặc đã cũ. Chỉ ghi các trường của lời đọc."""
    async with AsyncSessionLocal() as db:
        job = await db.get_one(LectureJob, UUID(job_id))
        lecture = await db.get_one(Lecture, job.lecture_id)
        deck = SlideDeckSpec.model_validate(lecture.deck_json)
        targets = slides_to_narrate(deck, set((job.run_input or {}).get("overwrite_slide_ids", [])))
        await update_progress(
            db, job, LectureJobStatus.GENERATING_DECK, 5, "Đang viết lời đọc..."
        )

    composer = LectureComposer()
    sem = asyncio.Semaphore(settings.AGENT_CHAPTER_BATCH_SIZE)
    # slide_id → (lời đọc, dấu vết của slide lúc viết)
    written: dict[str, tuple[str, str]] = {}
    errors: list[Exception] = []
    progress_lock = asyncio.Lock()
    done = 0

    async def write(slide: SlideSpec) -> None:
        nonlocal done
        async with sem:
            # Một slide lỗi không được làm mất lời đọc của các slide khác.
            try:
                script = await composer.write_narration(lecture=lecture, deck=deck, slide=slide)
                written[slide.slide_id] = (script, narration_source_hash(slide))
            except Exception as error:
                logger.warning("Narration of slide %s failed", slide.slide_id, exc_info=True)
                errors.append(error)
        async with progress_lock, AsyncSessionLocal() as db:
            done += 1
            await update_progress(
                db,
                job,
                LectureJobStatus.GENERATING_DECK,
                5 + 90 * done // len(targets),
                f"Đã viết lời đọc {done}/{len(targets)} slide",
            )

    await run_all(write(slide) for slide in targets)
    if targets and not written:
        # Ném lỗi tạm thời nếu có, để lecture_run chạy lại. Viết được vài slide thì không chạy lại,
        # vì phần đã viết chưa lưu nên phải viết lại tất cả.
        temporary = next((error for error in errors if is_temporary(error)), None)
        raise temporary or RuntimeError("No narration was written.")

    async def save(_: AsyncSession, job: LectureJob, lecture: Lecture) -> None:
        # Đọc deck mới nhất: giáo viên có thể đã sửa chữ trên slide; hash lúc viết sẽ báo lời cũ.
        latest = SlideDeckSpec.model_validate(lecture.deck_json)
        for slide in latest.slides:
            if slide.slide_id in written:
                slide.narration_script, slide.narration_source_hash = written[slide.slide_id]
                slide.narration_edited = False
        lecture.deck_json = latest.model_dump(mode="json")
        if failed := len(targets) - len(written):
            job.error_message = f"Chưa viết được lời đọc cho {failed}/{len(targets)} slide."

    return "completed" if await finish_run(UUID(job_id), save) else "skipped"
