"""Đưa hình gốc trong tài liệu lên slide lúc soạn: chọn ứng viên, liệt kê cho AI, chép file."""

import hashlib
import logging
from collections.abc import Collection
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import get_private_storage
from app.domains.lectures.models import Lecture
from app.domains.lectures.source import lesson_sections
from app.domains.materials.models import LearningMaterial, MaterialImage
from app.media.slide_spec import SlideSpec

# SlideCanvas không vẽ hình ở hai bố cục này.
LAYOUTS_WITHOUT_IMAGE = ("title", "two_column")
NEARBY_CHARS = 200

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SourceImage:
    """Một hình AI được chọn. `ref` là id ngắn đưa vào prompt, `target_key` là bản của bài."""

    ref: str
    source_key: str
    target_key: str
    section_code: str
    page_label: str
    width: int
    height: int
    nearby_text: str


def _page(image: MaterialImage) -> int | None:
    number = image.page_label.rsplit(" ", 1)[-1]  # "Page 3", "Slide 3" hoặc để trống
    return int(number) if number.isdigit() else None


def _in_lesson(image: MaterialImage, lecture: Lecture) -> bool:
    start, end = lecture.source_page_start, lecture.source_page_end
    if start is None:
        return True
    page = _page(image)
    return page is not None and start <= page and (end is None or page <= end)


async def lesson_images(db: AsyncSession, lecture: Lecture) -> list[SourceImage]:
    """Hình trong khoảng trang của bài, chỉ lấy từ học liệu của chính chủ bài."""
    if not lecture.include_images or lecture.material_id is None:
        return []
    rows = await db.scalars(
        select(MaterialImage)
        .join(LearningMaterial)
        .where(
            MaterialImage.material_id == lecture.material_id,
            LearningMaterial.user_id == lecture.user_id,
        )
        .order_by(MaterialImage.created_at)
    )
    found = sorted((i for i in rows if _in_lesson(i, lecture)), key=lambda i: _page(i) or 0)
    nearby = {
        s.section_code: " ".join(f"{s.heading}. {s.content}".split())[:NEARBY_CHARS]
        for s in await lesson_sections(db, lecture)
    }
    images: list[SourceImage] = []
    for number, image in enumerate({i.storage_key: i for i in found}.values(), start=1):
        # Tên theo khóa nguồn: soạn lại thì ghi đè đúng file cũ.
        name = hashlib.sha256(image.storage_key.encode()).hexdigest()[:16]
        images.append(
            SourceImage(
                ref=f"img_{number}",
                source_key=image.storage_key,
                target_key=f"lectures/{lecture.id}/visuals/{name}.png",
                section_code=image.section_code,
                page_label=image.page_label,
                width=image.width,
                height=image.height,
                nearby_text=nearby.get(image.section_code, ""),
            )
        )
    return images


def images_for_section(
    images: list[SourceImage], section_codes: Collection[str], used_keys: set[str]
) -> list[SourceImage]:
    return [i for i in images if i.section_code in section_codes and i.target_key not in used_keys]


def image_list_prompt(images: list[SourceImage]) -> str:
    """Danh sách hình cho prompt. Chữ cạnh hình lấy từ tài liệu nên cũng nằm trong thẻ dữ liệu."""
    if not images:
        return ""
    lines = "\n".join(
        f"{i.ref} | mục {i.section_code} | {i.page_label or 'không rõ trang'} | "
        f"{i.width}x{i.height} | gần đoạn: {i.nearby_text}"
        for i in images
    )
    return f"\nHÌNH GỐC TRONG TÀI LIỆU:\n<tai_lieu>\n{lines}\n</tai_lieu>"


async def attach_images(
    slides: list[SlideSpec],
    refs: list[str | None],
    images: list[SourceImage],
    used_keys: set[str],
) -> None:
    """Gắn hình AI đã chọn. `refs` xếp theo `slides`; id lạ hoặc đã dùng thì bỏ qua.

    Các phần soạn song song dùng chung `used_keys`, nên phải giữ chỗ trước khi chờ chép file.
    """
    available = {image.ref: image for image in images}
    for slide, ref in zip(slides, refs, strict=True):
        ref = (ref or "").strip(" []")
        if slide.layout in LAYOUTS_WITHOUT_IMAGE or ref not in available:
            continue
        image = available.pop(ref)
        if image.target_key in used_keys:
            continue
        used_keys.add(image.target_key)
        try:
            # Chép sang chỗ của bài để xóa học liệu không làm bài mất hình.
            await get_private_storage().copy_key(image.source_key, image.target_key)
        except Exception:
            # Thiếu một hình không đáng bỏ cả lần soạn: slide vẫn còn khung chờ.
            logger.warning("Could not copy image %s", image.source_key, exc_info=True)
            used_keys.discard(image.target_key)
            continue
        slide.image_key = image.target_key
        slide.image_source = "material"
        slide.image_prompt = None
