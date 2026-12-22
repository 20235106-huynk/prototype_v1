"""Đổi khóa file của slide thành URL để trình duyệt và Remotion mở được."""

from app.core.storage import get_storage
from app.media.slide_spec import SlideDeckSpec


def fill_media_urls(deck: SlideDeckSpec) -> None:
    """Điền image_url, audio_url từ image_key, audio_key. Sửa thẳng trên deck."""
    # TODO(PR-FLOW-08): File nằm ở bucket riêng tư thì trả URL có hạn.
    storage = get_storage()
    for slide in deck.slides:
        slide.image_url = storage.get_public_url(slide.image_key) if slide.image_key else None
        slide.audio_url = storage.get_public_url(slide.audio_key) if slide.audio_key else None
