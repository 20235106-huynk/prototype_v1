"""Lần chạy `image`: tạo hình AI cho các khung chờ giáo viên đã chọn."""

import asyncio
import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.domains.credits.service import CreditService
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus
from app.domains.lectures.slide_images import normalize_image, save_slide_image
from app.media import ImageGenService, SlideDeckSpec
from app.workers.common import MAX_MEDIA_CONCURRENCY, finish_run, lecture_run, update_progress

logger = logging.getLogger(__name__)


# TODO(PR-CORE-04): Lưu checkpoint sau từng hình, chạy lại thì bỏ qua hình đã có.
# TODO(PR-LIB-04): Hình mới vẽ được lưu vào kho; ghi DB bằng session riêng hoặc ghi lần lượt.
async def generate_slide_images(lecture_id: UUID, prompts: dict[str, str]) -> dict[str, str]:
    """Vẽ song song và lưu file. Trả slide_id → image_key của các hình thành công."""
    image_gen = ImageGenService()
    sem = asyncio.Semaphore(MAX_MEDIA_CONCURRENCY)
    keys: dict[str, str] = {}

    async def generate_one(slide_id: str, prompt: str) -> None:
        async with sem:
            # Một hình lỗi không được kéo đổ các hình khác; CancelledError vẫn bay ra.
            try:
                raw = await image_gen.generate_image(prompt=prompt)
                data, extension = await asyncio.to_thread(normalize_image, raw, as_png=True)
                keys[slide_id] = await save_slide_image(lecture_id, slide_id, data, extension)
            except Exception:
                logger.warning("Image of slide %s failed", slide_id, exc_info=True)

    await asyncio.gather(*(generate_one(*item) for item in prompts.items()))
    return keys


@lecture_run
async def run_image(ctx: dict[str, Any], job_id: str) -> str:
    """Tạo hình cho các slide của lần chạy, hoàn tiền cho từng hình lỗi."""
    async with AsyncSessionLocal() as db:
        job = await db.get_one(LectureJob, UUID(job_id))
        lecture_id, prompts = job.lecture_id, job.run_input["prompts"]
        await update_progress(db, job, LectureJobStatus.GENERATING_IMAGES, 10, "Đang vẽ hình...")
    keys = await generate_slide_images(lecture_id, prompts)

    async def save(db: AsyncSession, job: LectureJob, lecture: Lecture) -> None:
        # Đọc deck mới nhất: giáo viên có thể đã sửa slide khác trong lúc vẽ.
        deck = SlideDeckSpec.model_validate(lecture.deck_json)
        written = 0
        for slide in deck.slides:
            if slide.slide_id in keys:
                slide.image_key, slide.image_source = keys[slide.slide_id], "ai"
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
