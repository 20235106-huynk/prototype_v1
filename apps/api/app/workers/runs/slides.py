"""Lần chạy `slides`: soạn slide từ dàn ý đã duyệt, hoặc Tạo nhanh."""

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus, LectureStatus
from app.domains.lectures.schemas import OutlineSection
from app.domains.lectures.source import outline_source_hash, slides_source_hash
from app.workers.common import finish_run, lecture_run, run_event_publisher, update_progress


@lecture_run
async def run_slides(ctx: dict[str, Any], job_id: str) -> str:
    """Soạn cả bộ slide, không vẽ hình AI.

    Tạo nhanh (`run_input.propose_outline`) thì tự đề xuất dàn ý trước. Dàn ý mới và bộ slide chỉ
    ghi cùng một giao dịch khi cả lần chạy thành công, nên lỗi chặng nào dàn ý, slide cũ vẫn còn.
    """
    # TODO(PR-CORE-04): Lưu bản nháp vào deck_snapshot ngay khi soạn xong chữ; chạy lại thì khỏi
    # gọi LLM.
    # TODO(PR-PIPE-14): Slide có figure thì gọi render_figure, lưu image_key và image_source =
    # "drawn". FigureError thì bỏ figure, để khung chờ hình; lần chạy vẫn thành công.
    # TODO(PR-LIB-04): Slide chưa có hình tài liệu thì tìm find_matching_element trong kho, lưu
    # visual_element_id; báo số hình lấy từ kho và số khung chờ vào agent_trace, SSE.
    # TODO(PR-FLOW-11): Khóa dòng job và kiểm tra chưa cancelled trước khi ghi kết quả.
    async with AsyncSessionLocal() as db:
        job = await db.get_one(LectureJob, UUID(job_id))
        lecture = await db.get_one(Lecture, job.lecture_id)
        composer = LectureComposer()
        on_event = run_event_publisher(lecture.id, job.id)
        quick = bool((job.run_input or {}).get("propose_outline"))
        trace: list[dict[str, Any]] = []
        await update_progress(db, job, LectureJobStatus.ANALYZING, 5, "Đang đọc học liệu...")

        if quick:
            # Hash của đúng thông tin đã đưa cho AI.
            source_hash = outline_source_hash(lecture)
            await update_progress(db, job, LectureJobStatus.PLANNING, 10, "Đang đề xuất dàn ý...")
            outline, trace = await composer.propose_outline(
                db=db, lecture=lecture, on_event=on_event
            )
        else:
            outline = [OutlineSection.model_validate(s) for s in lecture.outline_json]
        outline_json = [section.model_dump() for section in outline]

        async def section_done(done: int, total: int) -> None:
            await update_progress(
                db,
                job,
                LectureJobStatus.GENERATING_DECK,
                20 + 70 * done // total,
                f"Đã soạn xong phần {done}/{total}.",
            )

        await update_progress(
            db, job, LectureJobStatus.GENERATING_DECK, 20, "Đang soạn slide..."
        )
        deck, write_trace = await composer.write_slides(
            db=db,
            lecture=lecture,
            outline=outline,
            on_event=on_event,
            on_section_done=section_done,
        )
    deck.outline_hash = slides_source_hash(outline_json)

    async def save(_: AsyncSession, job: LectureJob, lecture: Lecture) -> None:
        if quick:
            lecture.outline_json = outline_json
            lecture.outline_source_hash = source_hash
        if lecture.deck_json:
            lecture.deck_previous_json = lecture.deck_json
        lecture.deck_json = deck.model_dump(mode="json")
        lecture.slides_source_hash = deck.outline_hash
        lecture.status = LectureStatus.SLIDES_READY
        job.agent_trace = trace + write_trace

    return "completed" if await finish_run(UUID(job_id), save) else "skipped"
