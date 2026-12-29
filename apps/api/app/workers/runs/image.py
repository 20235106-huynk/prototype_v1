"""Lần chạy `image`: tạo hình AI cho các khung chờ giáo viên đã chọn."""

import asyncio
import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.domains.credits.service import CreditService
from app.domains.elements.models import ElementKind
from app.domains.elements.service import create_visual_element
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus
from app.domains.lectures.packs import resolve_subject_pack
from app.domains.lectures.slide_images import copy_element_image
from app.media import SlideDeckSpec
from app.workers.common import (
    DB_ERRORS,
    MAX_MEDIA_CONCURRENCY,
    can_retry,
    finish_run,
    lecture_run,
    run_all,
    save_checkpoint,
    update_progress,
)

logger = logging.getLogger(__name__)


async def _keep_image(
    job_id: UUID, slide_id: str, key: str, element_id: str | None
) -> None:
    def change(job: LectureJob) -> None:
        image_keys = job.run_input.get("image_keys", {}) | {slide_id: key}
        updated = job.run_input | {"image_keys": image_keys}
        if element_id is not None:
            element_ids = job.run_input.get("element_ids", {}) | {slide_id: element_id}
            updated = updated | {"element_ids": element_ids}
        job.run_input = updated

    await save_checkpoint(job_id, change)


async def generate_slide_images(
    job_id: UUID,
    lecture_id: UUID,
    user_id: UUID | None,
    subject_pack: str,
    style_prompt: str,
    prompts: dict[str, str],
    concepts: dict[str, str],
    kinds: dict[str, str],
) -> tuple[dict[str, str], dict[str, str], list[Exception]]:
    """Vẽ song song, lưu kho, chép sang bài và ghi checkpoint sau từng hình.

    Trả (slide_id → image_key, slide_id → visual_element_id, danh sách lỗi).
    """
    sem = asyncio.Semaphore(MAX_MEDIA_CONCURRENCY)
    keys: dict[str, str] = {}
    element_ids: dict[str, str] = {}
    errors: list[Exception] = []

    async def generate_one(slide_id: str, prompt: str) -> None:
        async with sem:
            # Một hình lỗi không được kéo đổ các hình khác; CancelledError vẫn bay ra.
            try:
                kind = ElementKind(kinds.get(slide_id, ElementKind.SCENE.value))
                element = await create_visual_element(
                    concept_text=concepts.get(slide_id, ""),
                    prompt=prompt,
                    subject_pack=subject_pack,
                    style_prompt=style_prompt,
                    kind=kind,
                    created_by_id=user_id,
                )
                key = await copy_element_image(lecture_id, slide_id, element.storage_key)
            except Exception as error:
                logger.warning("Image of slide %s failed", slide_id, exc_info=True)
                errors.append(error)
                return

            element_id: str | None = None
            try:
                # Mỗi hình một session ngắn riêng vì chạy song song.
                async with AsyncSessionLocal() as db:
                    db.add(element)
                    await db.flush()
                    saved_id = str(element.id)
                    await db.commit()
                    element_id = saved_id
            except DB_ERRORS:
                # Giáo viên đã trả tiền cho hình: lỗi lưu kho chỉ ghi log, vẫn gắn hình vào slide.
                logger.warning(
                    "Could not save visual element for slide %s", slide_id, exc_info=True
                )

            await _keep_image(job_id, slide_id, key, element_id)
            keys[slide_id] = key
            if element_id is not None:
                element_ids[slide_id] = element_id

    await run_all(generate_one(*item) for item in prompts.items())
    return keys, element_ids, errors


@lecture_run
async def run_image(ctx: dict[str, Any], job_id: str) -> str:
    """Tạo hình cho các slide của lần chạy, hoàn tiền cho từng hình lỗi.

    Lời nhắc nằm trong run_input và không đổi, nên hình đã vẽ ở lượt trước luôn dùng lại được.
    """
    async with AsyncSessionLocal() as db:
        job = await db.get_one(LectureJob, UUID(job_id))
        lecture = await db.get_one(Lecture, job.lecture_id)
        pack = await resolve_subject_pack(db, lecture.subject_pack, lecture.user_id)
        lecture_id = job.lecture_id
        user_id = job.user_id
        subject_pack = lecture.subject_pack
        style_prompt = pack.visual_style_prompt
        prompts: dict[str, str] = job.run_input["prompts"]
        kinds: dict[str, str] = job.run_input.get("kinds", {})
        drawn: dict[str, str] = job.run_input.get("image_keys", {})
        saved_elements: dict[str, str] = job.run_input.get("element_ids", {})
        deck = SlideDeckSpec.model_validate(lecture.deck_json)
        # Tên trong kho ai cũng thấy nên lấy từ gợi ý hoặc tiêu đề slide, không lấy lời nhắc tự gõ.
        concepts = {
            slide.slide_id: (slide.image_hint or "").strip() or slide.title
            for slide in deck.slides
        }
        await update_progress(db, job, LectureJobStatus.GENERATING_IMAGES, 10, "Đang vẽ hình...")
    missing = {slide_id: prompt for slide_id, prompt in prompts.items() if slide_id not in drawn}
    new_keys, new_element_ids, errors = await generate_slide_images(
        job.id,
        lecture_id,
        user_id,
        subject_pack,
        style_prompt,
        missing,
        concepts,
        kinds,
    )
    for error in errors:
        if can_retry(ctx, job, error):
            # lecture_run chạy lại và vẽ mọi hình còn thiếu, kể cả hình lỗi vì lý do khác.
            raise error
    keys = drawn | new_keys
    element_ids = saved_elements | new_element_ids

    async def save(db: AsyncSession, job: LectureJob, lecture: Lecture) -> None:
        # Đọc deck mới nhất: giáo viên có thể đã sửa slide khác trong lúc vẽ.
        deck = SlideDeckSpec.model_validate(lecture.deck_json)
        written = 0
        for slide in deck.slides:
            if slide.slide_id in keys:
                slide.image_key, slide.image_source = keys[slide.slide_id], "ai"
                slide.visual_element_id = element_ids.get(slide.slide_id)
                slide.image_prompt, slide.figure = prompts[slide.slide_id], None
                written += 1
        if not written:
            # lecture_run đặt failed và hoàn toàn bộ.
            raise RuntimeError("No image was generated.")
        lecture.deck_json = deck.model_dump(mode="json")

        failed = len(prompts) - written
        if failed:
            refund = job.credit_cost * failed // len(prompts)
            job.error_message = f"Không tạo được {failed}/{len(prompts)} hình."
            if refund:
                job.error_message += f" Đã hoàn {refund} credit."
                await CreditService.refund_for_job(
                    db,
                    user_id=job.user_id,
                    lecture_job_id=job.id,
                    amount=refund,
                    reason=f"{failed} hình không tạo được.",
                    idempotency_key=f"image_failed_refund:{job.id}",
                )

    return "completed" if await finish_run(UUID(job_id), save) else "skipped"
