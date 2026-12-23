"""Lần chạy `video`: đọc giọng rồi dựng MP4 từ bản chụp slide."""

import asyncio
import logging
from typing import Any
from uuid import UUID

from app.core.config import settings
from app.core.storage import StorageProvider
from app.domains.lectures.schemas import RenderOptions
from app.media import (
    FFmpegVideoAssembler,
    RemotionClient,
    SlideDeckSpec,
    SlideRenderer,
    SlideSpec,
    TTSService,
)
from app.media.tts import wav_duration_sec
from app.workers.common import MAX_MEDIA_CONCURRENCY, lecture_run

logger = logging.getLogger(__name__)


async def load_slide_images(
    slides: list[SlideSpec], storage: StorageProvider
) -> dict[int, bytes]:
    """Tải hình của các slide từ storage theo image_key. Khóa của kết quả là số thứ tự slide."""
    images: dict[int, bytes] = {}
    for slide in slides:
        if slide.image_key:
            images[slide.slide_number] = await storage.download_bytes(slide.image_key)
    return images


# TODO(PR-DS-09): Ảnh PNG phải có cả slide.elements.
def render_slide_pngs(
    deck: SlideDeckSpec, images: dict[int, bytes], *, show_citations: bool
) -> list[bytes]:
    """Dựng ảnh PNG cho từng slide (dùng khi dựng video bằng FFmpeg)."""
    renderer = SlideRenderer()
    return [
        renderer.render_slide_png(
            slide=slide,
            theme=deck.theme,
            deck_title=deck.deck_title,
            total_slides=len(deck.slides),
            generated_image_bytes=images.get(slide.slide_number),
            show_citations=show_citations,
        )
        for slide in deck.slides
    ]


# TODO(PR-PIPE-05): Tính audio_hash (lời đọc, giọng, tốc độ); hash khớp thì dùng lại âm thanh.
# TODO(PR-CORE-04): Bỏ qua slide đã có âm thanh đúng audio_hash, lưu checkpoint vào deck_snapshot.
async def synthesize_all_slides(
    *,
    lecture_id: UUID,
    deck: SlideDeckSpec,
    voice: str,
    language: str,
    speech_rate: float,
    tts: TTSService,
    storage: StorageProvider,
) -> list[tuple[bytes, str]]:
    """Đọc giọng cho mọi slide. Ghi audio_key, thời lượng vào slide; trả (âm thanh, đuôi file)."""
    sem = asyncio.Semaphore(MAX_MEDIA_CONCURRENCY)

    async def synthesize_one(slide: SlideSpec) -> tuple[bytes, str]:
        async with sem:
            audio_bytes, ext = await tts.synthesize(
                text=slide.narration_script,
                voice=voice,
                language=language,
                speech_rate=speech_rate,
                fallback_duration_sec=slide.estimated_duration_sec,
            )
            key = f"lectures/{lecture_id}/audio/{slide.slide_id}.{ext}"
            mime = "audio/mpeg" if ext == "mp3" else "audio/wav"
            await storage.upload_bytes(key, audio_bytes, content_type=mime)
            # TODO(PR-AI-04): Lưu thêm captions (mốc thời gian từng cụm từ) do TTS trả về.
            slide.audio_key = key
            duration = wav_duration_sec(audio_bytes, ext, slide.estimated_duration_sec)
            slide.estimated_duration_sec = round(duration + 0.6, 2)
            return audio_bytes, ext

    return await asyncio.gather(*(synthesize_one(slide) for slide in deck.slides))


async def render_mp4(
    deck: SlideDeckSpec,
    segments: list[tuple[bytes, bytes, str]],
    options: RenderOptions,
) -> bytes:
    """Xuất MP4 bằng Remotion; Remotion lỗi hoặc bị tắt thì ghép bằng FFmpeg.

    deck cần có sẵn image_url, audio_url (fill_media_urls). segments: (PNG, âm thanh, đuôi file).
    """
    if settings.RENDERER_ENGINE == "remotion":
        try:
            return await RemotionClient().render_video(
                deck, render_options=options.model_dump(mode="json")
            )
        except Exception as error:
            logger.warning("Remotion service failed (%s); falling back to FFmpeg.", error)
    return await FFmpegVideoAssembler().assemble(segments)


@lecture_run
async def run_video(ctx: dict[str, Any], job_id: str) -> str:
    """Dựng video từ job.deck_snapshot.

    1. Đọc bản chụp slide (không đọc deck_json, vì giáo viên vẫn được sửa trong lúc dựng).
    2. load_slide_images, render_slide_pngs.
    3. synthesize_all_slides.
    4. fill_media_urls (media/slide_urls.py), rồi render_mp4.
    5. Lưu MP4 theo ID lần chạy và ghi job.video_key, để video cũ còn nguyên.
    """
    # TODO(PR-FLOW-07): Tính input_hash từ phần nhìn thấy, lời đọc, giọng và tùy chọn video.
    raise NotImplementedError("PR-FLOW-07")
