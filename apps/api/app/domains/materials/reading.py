"""Đọc chữ, hình của các trang rồi nối vào tài liệu. Dùng chung cho route và worker."""

import hashlib
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import get_private_storage
from app.domains.materials import images as material_images
from app.domains.materials.images import ExtractedImage, nearest_section
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import LearningMaterial, MaterialImage, MaterialSection
from app.domains.materials.parser import (
    DocumentProcessor,
    inherit_headings,
    pages_in,
    to_ranges,
)


@dataclass
class PagesRead:
    sections: list[dict[str, Any]] = field(default_factory=list)
    images: list[ExtractedImage] = field(default_factory=list)
    ocr_used: bool = False


async def read_pages(
    processor: DocumentProcessor, material: LearningMaterial, content: bytes, pages: set[int]
) -> PagesRead:
    """Đọc các trang `pages` của file gốc. Chưa ghi gì vào DB."""
    result = PagesRead()
    for run in to_ranges(pages):
        processed = await processor.process(
            filename=material.filename,
            content=content,
            content_type=material.content_type,
            page_range=(run["page_start"], run["page_end"]),
        )
        result.sections.extend(processed.sections)
        result.images.extend(processed.images)
        result.ocr_used = result.ocr_used or processed.ocr_used
    return result


def no_text_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="Không đọc được chữ nào trong khoảng trang này. Vui lòng chọn trang khác.",
    )


async def store_images(
    user_id: uuid.UUID, material_id: uuid.UUID, images: Iterable[ExtractedImage]
) -> dict[str, ExtractedImage]:
    """Tải hình lên trước khi khóa DB. Khóa theo nội dung nên tải lại chỉ ghi đè chính nó."""
    stored: dict[str, ExtractedImage] = {}
    for image in images:
        digest = hashlib.sha256(image.data).hexdigest()[:16]
        key = f"materials/{user_id}/{material_id}/images/{digest}.png"
        if key not in stored:
            await get_private_storage().upload_bytes(key, image.data, content_type="image/png")
            stored[key] = image
    return stored


def add_images(
    db: AsyncSession,
    material: LearningMaterial,
    images: dict[str, ExtractedImage],
    sections: list[MaterialSection],
) -> None:
    label = "Slide" if Path(material.filename).suffix.lower() == ".pptx" else "Page"
    for key, image in images.items():
        db.add(
            MaterialImage(
                material_id=material.id,
                section_code=nearest_section(image, sections),
                page_label=f"{label} {image.page}" if image.page else "",
                storage_key=key,
                width=image.width,
                height=image.height,
            )
        )


async def append_pages(
    db: AsyncSession,
    material: LearningMaterial,
    *,
    pages: set[int],
    sections: list[dict[str, Any]],
    ocr_used: bool,
    images: dict[str, ExtractedImage],
) -> None:
    """Nối các mục vừa đọc; mã sec_XX cũ không đổi. Bên gọi đang khóa dòng `material` và commit."""
    indexer = MaterialIndexer()
    already_read = pages_in(material.pages_read or [])
    new_pages = pages - already_read

    # Yêu cầu song song có thể vừa đọc mất một phần: bỏ các mục đụng vào trang đó.
    fresh: list[dict[str, Any]] = []
    for sec in sections:
        covered = set(range(sec["page_start"], sec["page_end"] + 1))
        if covered <= pages - already_read:
            fresh.append(sec)
        else:
            new_pages -= covered

    existing = await indexer.list_sections(db, material.id)
    last_headings = {s.page_end: s.heading for s in existing if s.page_end is not None}
    inherit_headings(fresh, last_headings)
    next_index = max((s.section_index for s in existing), default=0) + 1
    nodes = await indexer.add_sections(
        db, material=material, sections=fresh, first_index=next_index
    )

    # Đang giữ khóa nên thấy đủ hình mà yêu cầu song song đã ghi.
    saved = set(
        await db.scalars(
            select(MaterialImage.storage_key).where(MaterialImage.material_id == material.id)
        )
    )
    room = max(0, material_images.MAX_IMAGES - len(saved))
    new_images = [(key, image) for key, image in images.items() if key not in saved]
    add_images(db, material, dict(new_images[:room]), nodes)

    ordered = await indexer.list_sections(db, material.id)
    material.sections_json = [
        {
            "index": s.section_index,
            "heading": s.heading,
            "content": s.content,
            "char_count": s.char_count,
            "page_start": s.page_start,
            "page_end": s.page_end,
            "page_label": s.page_label,
        }
        for s in ordered
    ]
    material.extracted_text = "\n\n".join(s.content for s in ordered)
    material.char_count = len(material.extracted_text)
    material.ocr_used = material.ocr_used or ocr_used
    material.pages_read = to_ranges(already_read | new_pages)
