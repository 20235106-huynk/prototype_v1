"""Đổi khóa file của slide thành URL ký có hạn để trình duyệt mở được."""

from app.core.storage import get_private_storage
from app.media.slide_spec import SlideDeckSpec


async def fill_media_urls(deck: SlideDeckSpec) -> None:
    """Điền image_url, audio_url từ image_key, audio_key. Sửa thẳng trên deck."""
    keys = [
        key
        for slide in deck.slides
        for key in (slide.image_key, slide.audio_key)
        if key
    ]
    urls = await get_private_storage().get_signed_urls(keys)
    for slide in deck.slides:
        slide.image_url = urls[slide.image_key] if slide.image_key else None
        slide.audio_url = urls[slide.audio_key] if slide.audio_key else None
