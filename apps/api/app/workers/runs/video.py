"""Lần chạy `video`: đọc giọng rồi dựng MP4 từ bản chụp slide."""

import asyncio
import logging
from collections.abc import Sequence
from functools import partial
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.storage import StorageProvider, get_private_storage
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus
from app.domains.lectures.narration import voice_slide
from app.domains.lectures.runs import FINISHED_STATUSES
from app.domains.lectures.schemas import RenderOptions, VideoCustomization
from app.domains.lectures.video_files import video_file_key
from app.domains.pronunciations.text import PronunciationEntry, deserialize_pronunciations
from app.media import (
    FFmpegVideoAssembler,
    RemotionClient,
    SlideDeckSpec,
    SlideRenderer,
    SlideSpec,
)
from app.media.slide_spec import DEFAULT_PAUSE_SEC, effective_pause_sec, video_slides
from app.workers.common import (
    MAX_MEDIA_CONCURRENCY,
    VIDEO_RUN_TIMEOUT_SEC,
    RunStopped,
    finish_run,
    lecture_run,
    parse_render_options,
    run_all,
    update_progress,
)

logger = logging.getLogger(__name__)

# Khoảng lặng sau lời đọc của mỗi slide.
PAUSE_SEC = DEFAULT_PAUSE_SEC
# URL có hạn và mốc phụ đề chỉ dùng lúc dựng, không lưu.
_TEMPORARY_URLS = {"slides": {"__all__": {"image_url", "audio_url", "captions"}}}


async def load_slide_images(
    slides: list[SlideSpec], storage: StorageProvider
) -> dict[int, bytes]:
    """Tải hình của các slide từ storage theo image_key. Khóa của kết quả là số thứ tự slide."""
    images: dict[int, bytes] = {}
    for slide in slides:
        if slide.image_key:
            images[slide.slide_number] = await storage.download_bytes(slide.image_key)
    return images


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


async def _mark_voiced(job_id: UUID) -> None:
    """Ghi lại là có tốn tiền đọc giọng: dừng sau đó thì không hoàn (spec/11, mục 5).

    Lần chạy đã dừng thì ném RunStopped để khỏi gọi TTS.
    """
    async with AsyncSessionLocal() as db:
        job = await db.get_one(LectureJob, job_id, with_for_update=True)
        if job.status in FINISHED_STATUSES:
            raise RunStopped
        job.run_input = job.run_input | {"voiced": True}
        await db.commit()


async def voice_all_slides(
    job: LectureJob,
    deck: SlideDeckSpec,
    options: VideoCustomization,
    *,
    language: str,
    pronunciations: Sequence[PronunciationEntry] = (),
) -> list[tuple[bytes, str]]:
    """Đọc giọng cho mọi slide, dùng lại đoạn đã có. Trả (âm thanh, đuôi file) từng slide."""
    sem = asyncio.Semaphore(MAX_MEDIA_CONCURRENCY)
    marking = asyncio.Lock()
    marked = False

    async def mark_once() -> None:
        # Ghi trước khi gọi TTS. Ghi sau thì worker tắt giữa lúc lưu âm thanh và lúc ghi, lượt chạy
        # lại thấy đoạn đã lưu nên không biết là đã tốn tiền.
        nonlocal marked
        async with marking:
            if not marked:
                await _mark_voiced(job.id)
                marked = True

    async def voice_one(slide: SlideSpec) -> tuple[bytes, str]:
        async with sem:
            spoken = await voice_slide(
                job.lecture_id,
                slide,
                voice=options.voice,
                language=language,
                speech_rate=options.speech_rate,
                before_tts=mark_once,
                pronunciations=pronunciations,
            )
        slide.captions = spoken.captions
        # Tối thiểu 2 giây, như renderer, để mốc chapters khớp với video.
        slide.estimated_duration_sec = max(
            2.0, round(spoken.duration_sec + effective_pause_sec(slide), 2)
        )
        return spoken.data, spoken.ext

    return await run_all(voice_one(slide) for slide in deck.slides)


async def render_mp4(
    job: LectureJob, deck: SlideDeckSpec, audio: list[tuple[bytes, str]], options: RenderOptions
) -> bytes:
    """Xuất MP4 bằng Remotion; Remotion lỗi hoặc bị tắt thì ghép ảnh tĩnh bằng FFmpeg."""
    storage = get_private_storage()
    if settings.RENDERER_ENGINE == "remotion":
        try:
            for slide in deck.slides:
                slide.audio_url = await storage.get_internal_url(slide.audio_key)
                if slide.image_key:
                    slide.image_url = await storage.get_internal_url(slide.image_key)
            return await RemotionClient(str(job.id)).render_video(
                deck, render_options=options.model_dump(mode="json")
            )
        except Exception as error:
            logger.warning("Remotion service failed (%r); falling back to FFmpeg.", error)
            # Renderer cũng báo lỗi khi giáo viên bấm Dừng. API đã lưu cancelled thì dòng dưới ném
            # RunStopped. API chỉ lưu sau khi renderer trả lời lệnh hủy, nên có thể chưa kịp: lúc đó
            # FFmpeg vẫn chạy, tới nhịp heartbeat kế mới bị tắt.
            async with AsyncSessionLocal() as db:
                await update_progress(
                    db, job, LectureJobStatus.ASSEMBLING_VIDEO, 50, "Đang dựng video dạng ảnh tĩnh..."
                )
    images = await load_slide_images(deck.slides, storage)
    pngs = await asyncio.to_thread(
        render_slide_pngs, deck, images, show_citations=options.slide.show_citations
    )
    segments = [
        (png, data, ext, slide.estimated_duration_sec)
        for png, (data, ext), slide in zip(pngs, audio, deck.slides, strict=True)
    ]
    return await FFmpegVideoAssembler().assemble(segments)


def video_chapters(deck: SlideDeckSpec) -> list[dict[str, Any]]:
    """Mốc giây bắt đầu của từng slide trong video."""
    chapters, start = [], 0.0
    for slide in video_slides(deck):
        chapters.append({"title": slide.title, "start_sec": round(start, 2)})
        start += slide.estimated_duration_sec
    return chapters


@partial(lecture_run, timeout_sec=VIDEO_RUN_TIMEOUT_SEC)
async def run_video(ctx: dict[str, Any], job_id: str) -> str:
    """Dựng video từ job.deck_snapshot, không đọc deck_json: giáo viên vẫn được sửa lúc dựng."""
    async with AsyncSessionLocal() as db:
        job = await db.get_one(LectureJob, UUID(job_id))
        lecture = await db.get_one(Lecture, job.lecture_id)
        language = job.run_input.get("language", lecture.language)
        pronunciations = deserialize_pronunciations((job.run_input or {}).get("pronunciations"))
        deck = SlideDeckSpec.model_validate(job.deck_snapshot)
        visible = video_slides(deck)
        if not visible:
            raise RuntimeError("Không có slide nào để dựng video.")
        video_deck = deck.model_copy(
            update={
                "slides": [
                    slide.model_copy(update={"slide_number": number})
                    for number, slide in enumerate(visible, start=1)
                ]
            }
        )
        options = parse_render_options(job.render_options)
        options.video = VideoCustomization.model_validate(job.run_input["video"])
        await update_progress(
            db, job, LectureJobStatus.SYNTHESIZING_AUDIO, 10, "Đang đọc giọng..."
        )
    audio = await voice_all_slides(
        job, video_deck, options.video, language=language, pronunciations=pronunciations
    )

    async with AsyncSessionLocal() as db:
        await update_progress(
            db, job, LectureJobStatus.ASSEMBLING_VIDEO, 40, "Đang dựng video, có thể mất vài phút..."
        )
    video = await render_mp4(job, video_deck, audio, options)
    key = await get_private_storage().upload_bytes(
        video_file_key(job.lecture_id, job.id), video, content_type="video/mp4"
    )

    async def save(_: AsyncSession, job: LectureJob, lecture: Lecture) -> None:
        job.video_key = key
        job.video_chapters = video_chapters(video_deck)
        job.voice = options.video.voice
        # Giữ audio_hash từng slide để lần sau biết slide nào phải đọc lại.
        job.deck_snapshot = video_deck.model_dump(mode="json", exclude=_TEMPORARY_URLS)
        # Lần sau mở lại, web chọn sẵn giọng và tùy chọn vừa dùng.
        lecture.render_options = parse_render_options(lecture.render_options).model_copy(
            update={"video": options.video}
        ).model_dump(mode="json")

    return "completed" if await finish_run(UUID(job_id), save) else "skipped"
