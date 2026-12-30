"""Lần chạy `slide_rewrite`: AI soạn lại một slide."""

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus
from app.media.slide_spec import SlideDeckSpec, SlideSpec
from app.workers.common import finish_run, lecture_run, run_event_publisher, update_progress

# Soạn lại chữ không đụng tới hình và lời đọc; lời đọc cũ đi thì hash tự báo.
KEPT_FIELDS = (
    "slide_id",
    "slide_number",
    "image_key",
    "image_source",
    "visual_element_id",
    "figure",
    "audio_key",
    "audio_hash",
    "voice_takes",
    "narration_script",
    "narration_source_hash",
    "narration_edited",
    "pause_after_sec",
    "hidden_from_video",
    "estimated_duration_sec",
)


def _position(slides: list[SlideSpec], slide_id: str) -> int:
    for index, slide in enumerate(slides):
        if slide.slide_id == slide_id:
            return index
    raise RuntimeError(f"Slide {slide_id} is gone.")  # lecture_run đặt failed và hoàn tiền


@lecture_run
async def run_slide_rewrite(ctx: dict[str, Any], job_id: str) -> str:
    """Soạn lại đúng slide trong job.target_slide_ids, cất bản cũ vào previous_slide."""
    async with AsyncSessionLocal() as db:
        job = await db.get_one(LectureJob, UUID(job_id))
        lecture = await db.get_one(Lecture, job.lecture_id)
        slide_id = job.target_slide_ids[0]
        slides = SlideDeckSpec.model_validate(lecture.deck_json).slides
        index = _position(slides, slide_id)
        await update_progress(
            db, job, LectureJobStatus.GENERATING_DECK, 20, "Đang soạn lại slide..."
        )
        written, trace = await LectureComposer().rewrite_slide(
            db=db,
            lecture=lecture,
            slide=slides[index],
            previous_title=slides[index - 1].title if index > 0 else None,
            next_title=slides[index + 1].title if index + 1 < len(slides) else None,
            on_event=run_event_publisher(lecture.id, job.id),
        )

    async def save(_: AsyncSession, job: LectureJob, lecture: Lecture) -> None:
        # Đọc deck mới nhất: giáo viên có thể đã sửa trong lúc AI soạn.
        deck = SlideDeckSpec.model_validate(lecture.deck_json)
        index = _position(deck.slides, slide_id)
        old = deck.slides[index]
        new = written.model_copy(update={name: getattr(old, name) for name in KEPT_FIELDS})
        new.previous_slide = old.model_dump(mode="json", exclude={"previous_slide"})
        # Chỉ thay đúng phần tử này trong JSON, các slide khác giữ nguyên như đang lưu.
        stored = list(lecture.deck_json["slides"])
        stored[index] = new.model_dump(mode="json")
        lecture.deck_json = lecture.deck_json | {"slides": stored}
        job.agent_trace = trace

    return "completed" if await finish_run(UUID(job_id), save) else "skipped"
