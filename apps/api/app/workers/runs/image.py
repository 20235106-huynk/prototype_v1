"""Lần chạy `image`: tạo hình AI cho các khung chờ giáo viên đã chọn."""

import asyncio
from typing import Any
from uuid import UUID

from app.core.storage import StorageProvider
from app.media import ImageGenService, SlideSpec
from app.workers.common import MAX_MEDIA_CONCURRENCY, lecture_run


# TODO(PR-PIPE-08): Hình nào lỗi thì chỉ bỏ hình đó và hoàn riêng (khóa
# image_failed_refund:{job_id}). Tên file có mã hash để trình duyệt không dùng ảnh cũ.
# TODO(PR-CORE-04): Lưu checkpoint sau từng hình, chạy lại thì bỏ qua hình đã có.
# TODO(PR-LIB-04): Hình mới vẽ được lưu vào kho; ghi DB bằng session riêng hoặc ghi lần lượt.
async def generate_slide_images(
    lecture_id: UUID,
    slides: list[SlideSpec],
    image_gen: ImageGenService,
    storage: StorageProvider,
) -> None:
    """Vẽ song song, lưu file và ghi image_key vào từng slide."""
    sem = asyncio.Semaphore(MAX_MEDIA_CONCURRENCY)

    async def generate_one(slide: SlideSpec) -> None:
        async with sem:
            image_bytes = await image_gen.generate_image(prompt=slide.image_prompt or slide.title)
            key = f"lectures/{lecture_id}/visuals/{slide.slide_id}.png"
            await storage.upload_bytes(key, image_bytes, content_type="image/png")
            slide.image_key = key
            slide.image_source = "ai"
            slide.figure = None  # hình đã thay, thông số cũ không còn đúng

    await asyncio.gather(*(generate_one(slide) for slide in slides))


@lecture_run
async def run_image(ctx: dict[str, Any], job_id: str) -> str:
    """Tạo hình cho các slide trong job.target_slide_ids.

    1. Đọc job, bài giảng; lấy gợi ý giáo viên đã sửa trong job.run_input.
    2. Gọi generate_slide_images.
    3. Ghi hình vào đúng các slide trong deck_json.
    4. Hoàn tiền cho từng hình lỗi.
    """
    raise NotImplementedError("PR-PIPE-08")
