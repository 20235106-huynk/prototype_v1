"""Lần chạy `slides`: soạn slide từ dàn ý đã duyệt, hoặc Tạo nhanh."""

import asyncio
import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.domains.elements.service import find_matching_element
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus, LectureStatus
from app.domains.lectures.schemas import OutlineSection
from app.domains.lectures.slide_images import copy_element_image, draw_figure, set_drawn_figure
from app.domains.lectures.slides_draft import SlidesDraft, slides_input_hash, usable_draft
from app.domains.lectures.source import outline_source_hash, slides_source_hash
from app.domains.lectures.source_images import LAYOUTS_WITHOUT_IMAGE
from app.media.figures import figure_file_name
from app.media.slide_spec import SlideSpec
from app.ports.registry import installed
from app.workers.common import (
    finish_run,
    lecture_run,
    run_event_publisher,
    save_checkpoint,
    update_progress,
)

logger = logging.getLogger(__name__)


async def draw_figures(lecture_id: UUID, slides: list[SlideSpec]) -> list[dict[str, Any]]:
    """Vẽ mọi figure của bộ slide. Hình lỗi thì để khung chờ; trả nhật ký các hình lỗi."""
    same: dict[str, list[SlideSpec]] = {}  # cùng thông số thì chỉ vẽ một lần
    for slide in slides:
        if slide.figure:
            same.setdefault(figure_file_name(slide.figure), []).append(slide)
    failed: list[dict[str, Any]] = []

    async def draw(group: list[SlideSpec]) -> None:
        figure = group[0].figure
        try:
            key = await draw_figure(lecture_id, figure)
        except Exception as error:
            # Một hình lỗi không đáng bỏ cả lần soạn; CancelledError vẫn bay ra.
            logger.warning("Figure of lecture %s failed", lecture_id, exc_info=True)
            for slide in group:
                slide.figure = None
                slide.image_hint = slide.image_hint or slide.title
                detail = f"Không vẽ được hình của slide '{slide.title}': {error}"
                failed.append(
                    {"agent": "FigureRenderer", "action": "figure_failed", "detail": detail}
                )
            return
        for slide in group:
            set_drawn_figure(slide, figure, key)

    await asyncio.gather(*(draw(group) for group in same.values()))
    return failed


async def reuse_library_images(
    lecture_id: UUID, subject_pack: str, slides: list[SlideSpec]
) -> tuple[int, int]:
    """Tìm hình có sẵn trong kho cho các khung chờ. Trả (số hình đã dùng, số chỗ còn chờ)."""
    reused = 0
    for slide in slides:
        if (
            not (slide.image_prompt or slide.image_hint)
            or slide.image_key
            or slide.figure
            or slide.layout in LAYOUTS_WITHOUT_IMAGE
        ):
            continue
        try:
            # Mỗi slide một giao dịch ngắn riêng để tránh deadlock khi nhiều lần chạy song song.
            async with AsyncSessionLocal() as db:
                element = await find_matching_element(
                    db,
                    concept_text=slide.image_hint or slide.title,
                    subject_pack=subject_pack,
                )
                if element is None:
                    continue
                element_id = str(element.id)
                key = await copy_element_image(lecture_id, slide.slide_id, element.storage_key)
                await db.commit()
        except Exception:
            # Lỗi tìm kho hoặc chép file không dừng lần soạn; CancelledError vẫn bay ra.
            logger.warning(
                "Element library lookup failed for lecture %s slide %s",
                lecture_id,
                slide.slide_id,
                exc_info=True,
            )
            continue
        slide.image_key = key
        slide.image_source = "ai"
        slide.visual_element_id = element_id
        reused += 1
    waiting = sum(
        1 for slide in slides if (slide.image_prompt or slide.image_hint) and not slide.image_key
    )
    return reused, waiting


async def write_draft(
    db: AsyncSession, job: LectureJob, lecture: Lecture, *, quick: bool, input_hash: str
) -> SlidesDraft:
    """Gọi AI đề xuất dàn ý (Tạo nhanh) và soạn chữ cho cả bộ slide."""
    composer = LectureComposer()
    on_event = run_event_publisher(lecture.id, job.id)
    trace: list[dict[str, Any]] = []
    if quick:
        await update_progress(db, job, LectureJobStatus.PLANNING, 10, "Đang đề xuất dàn ý...")
        outline, trace = await composer.propose_outline(db=db, lecture=lecture, on_event=on_event)
    else:
        outline = [OutlineSection.model_validate(s) for s in lecture.outline_json]

    async def section_done(done: int, total: int) -> None:
        await update_progress(
            db,
            job,
            LectureJobStatus.GENERATING_DECK,
            20 + 70 * done // total,
            f"Đã soạn xong {done}/{total} phần."
            if done < total
            else "Đang đọc lại và tinh chỉnh cả bài...",
        )

    await update_progress(db, job, LectureJobStatus.GENERATING_DECK, 20, "Đang soạn slide...")
    deck, write_trace = await composer.write_slides(
        db=db,
        lecture=lecture,
        outline=outline,
        on_event=on_event,
        on_section_done=section_done,
    )
    return SlidesDraft(
        input_hash=input_hash, outline=outline, deck=deck, trace=trace + write_trace
    )


@lecture_run
async def run_slides(ctx: dict[str, Any], job_id: str) -> str:
    """Soạn cả bộ slide, không vẽ hình AI.

    Tạo nhanh (`run_input.propose_outline`) thì tự đề xuất dàn ý trước. Dàn ý mới và bộ slide chỉ
    ghi cùng một giao dịch khi cả lần chạy thành công, nên lỗi chặng nào dàn ý, slide cũ vẫn còn.
    Soạn xong chữ thì lưu bản nháp vào lần chạy, để ARQ chạy lại thì đi tiếp từ đó.
    """
    async with AsyncSessionLocal() as db:
        job = await db.get_one(LectureJob, UUID(job_id))
        lecture = await db.get_one(Lecture, job.lecture_id)
        quick = bool((job.run_input or {}).get("propose_outline"))
        await update_progress(db, job, LectureJobStatus.ANALYZING, 5, "Đang đọc học liệu...")

        # Hai hash của đúng thông tin sắp đưa cho AI.
        source_hash = outline_source_hash(lecture)
        input_hash = await slides_input_hash(db, lecture, quick=quick)
        draft = usable_draft(job.deck_snapshot, input_hash)
        if draft is None:
            draft = await write_draft(db, job, lecture, quick=quick, input_hash=input_hash)
            saved_draft = draft.model_dump(mode="json")
            await save_checkpoint(job.id, lambda run: setattr(run, "deck_snapshot", saved_draft))

        deck, trace = draft.deck, draft.trace
        if any(slide.figure for slide in deck.slides):
            await update_progress(
                db, job, LectureJobStatus.GENERATING_DECK, 92, "Đang vẽ hình khoa học..."
            )
            trace += await draw_figures(lecture.id, deck.slides)
        reused, waiting = await reuse_library_images(lecture.id, lecture.subject_pack, deck.slides)
        if reused or waiting:
            detail = f"Đã dùng {reused} hình có sẵn, {waiting} chỗ chờ thêm hình"
            await update_progress(db, job, LectureJobStatus.GENERATING_DECK, 95, detail)
            trace.append({"agent": "ElementLibrary", "action": "images_reused", "detail": detail})
    outline_json = [section.model_dump() for section in draft.outline]
    deck.outline_hash = slides_source_hash(outline_json)

    async def save(_: AsyncSession, job: LectureJob, lecture: Lecture) -> None:
        if quick:
            lecture.outline_json = outline_json
            lecture.outline_source_hash = source_hash
        if lecture.deck_json:
            lecture.deck_previous_json = lecture.deck_json
        lecture.deck_json = deck.model_dump(mode="json")
        lecture.slides_source_hash = deck.outline_hash
        module = installed().subjects.get(lecture.subject_pack)
        lecture.pack_version = module.manifest.version if module is not None else None
        lecture.status = LectureStatus.SLIDES_READY
        job.agent_trace = trace
        job.deck_snapshot = None  # bản nháp đã thành slide thật

    return "completed" if await finish_run(UUID(job_id), save) else "skipped"
