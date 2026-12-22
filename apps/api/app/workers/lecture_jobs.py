import asyncio
import io
import logging
import wave
from typing import Any
from uuid import UUID

import httpx

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.redis import publish_lecture_event
from app.core.storage import get_storage
from app.domains.credits.service import CreditService
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import LectureJob, LectureJobStatus, LectureOutputMode
from app.domains.lectures.schemas import RenderOptions
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import LearningMaterial
from app.media import (
    FFmpegVideoAssembler,
    ImageGenService,
    RemotionClient,
    SlideDeckSpec,
    SlideRenderer,
    SlideSpec,
    TTSService,
    resolve_theme,
)

logger = logging.getLogger(__name__)

# Cap parallel Runpod requests per job so a 20-slide deck doesn't exhaust worker slots.
MAX_MEDIA_CONCURRENCY = 3


# TODO(PR-CORE-05): Mỗi chặng phải làm mới job.updated_at để job dài không bị thu hồi nhầm.
async def _update_progress(
    db: Any,
    job: LectureJob,
    status: LectureJobStatus,
    progress: int,
    message: str,
) -> None:
    # TODO(PR-FLOW-11): Trước mỗi chặng, đọc lại trạng thái; đã cancelled thì dừng.
    job.status = status
    job.progress = progress
    await db.commit()
    await publish_lecture_event(
        str(job.id),
        "progress",
        {
            "job_id": str(job.id),
            "status": status.value,
            "progress": progress,
            "message": message,
        },
    )


def _wav_duration_sec(audio_bytes: bytes, ext: str, fallback: float) -> float:
    """Reads actual WAV duration so Remotion slide frames stay in sync with voiceover."""
    if ext == "wav":
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                rate = wf.getframerate()
                if rate > 0:
                    return round(wf.getnframes() / float(rate), 2)
        except Exception:
            pass
    return fallback


def _parse_render_options(raw: dict[str, Any] | None) -> RenderOptions:
    if not raw:
        return RenderOptions()
    try:
        return RenderOptions.model_validate(raw)
    except Exception:
        return RenderOptions()


# TODO(PR-FLOW-05): Tải hình từ storage theo key của bài, không tải URL lưu trong slide.
async def _download_existing_images(slides: list[SlideSpec]) -> dict[int, bytes]:
    slides_with_urls = [s for s in slides if s.image_url]
    if not slides_with_urls:
        return {}
    downloaded: dict[int, bytes] = {}
    async with httpx.AsyncClient(timeout=20.0) as client:
        for s in slides_with_urls:
            try:
                resp = await client.get(s.image_url or "")
                if resp.status_code == 200:
                    downloaded[s.slide_number] = resp.content
            except Exception:
                pass
    return downloaded


# TODO(PR-PIPE-05): Thêm _compute_audio_hash(lời đọc, giọng, tốc độ); hash khớp thì dùng lại âm
# thanh.
async def _synthesize_all_slides(
    *,
    job: LectureJob,
    deck: SlideDeckSpec,
    slide_pngs: list[bytes],
    speech_rate: float,
    tts: TTSService,
    storage: Any,
) -> list[tuple[bytes, bytes, str]]:
    sem = asyncio.Semaphore(MAX_MEDIA_CONCURRENCY)

    # TODO(PR-CORE-04): Bỏ qua slide đã có âm thanh đúng audio_hash, lưu checkpoint vào
    # deck_snapshot.
    async def synth_one(slide: SlideSpec) -> tuple[bytes, str]:
        async with sem:
            audio_bytes, ext = await tts.synthesize(
                text=slide.narration_script,
                voice=job.voice,
                language=job.language,
                speech_rate=speech_rate,
                fallback_duration_sec=slide.estimated_duration_sec,
            )
            audio_key = f"lectures/{job.id}/audio/slide_{slide.slide_number:03d}.{ext}"
            mime = "audio/mpeg" if ext == "mp3" else "audio/wav"
            await storage.upload_bytes(audio_key, audio_bytes, content_type=mime)
            # TODO(PR-AI-04): Lưu thêm captions (mốc thời gian từng cụm từ) do TTS trả về vào slide.
            slide.audio_url = storage.get_public_url(audio_key)
            actual_dur = _wav_duration_sec(audio_bytes, ext, slide.estimated_duration_sec)
            slide.estimated_duration_sec = round(actual_dur + 0.6, 2)
            return audio_bytes, ext

    synthesized = await asyncio.gather(*(synth_one(s) for s in deck.slides))
    return [
        (png_bytes, audio_bytes, ext)
        for png_bytes, (audio_bytes, ext) in zip(slide_pngs, synthesized, strict=True)
    ]


# TODO(PR-FLOW-03): Tách lần chạy outline: lưu outline_json, bài draft chuyển sang outline_ready.
# TODO(PR-FLOW-04): Lần chạy slides: soạn từ outline_json, chỉ thay deck_json khi cả lần chạy xong.
# TODO(PR-FLOW-06): Thêm lần chạy narration: chỉ viết slide thiếu hoặc cũ, giữ lời giáo viên đã sửa.
# TODO(PR-PIPE-02): Thêm job index_material_job: OCR tài liệu dài, đặt indexing_status ready/failed.
async def process_lecture_job(ctx: dict[str, Any], job_id_str: str) -> str:
    job_id = UUID(job_id_str)
    composer = LectureComposer(indexer=MaterialIndexer())
    image_gen = ImageGenService()
    tts = TTSService()
    slide_renderer = SlideRenderer()
    remotion = RemotionClient()
    ffmpeg_fallback = FFmpegVideoAssembler()
    storage = get_storage()

    async with AsyncSessionLocal() as db:
        job = await db.get(LectureJob, job_id)
        if not job:
            logger.error("LectureJob %s not found.", job_id_str)
            return "not_found"

        material = await db.get(LearningMaterial, job.material_id)
        if not material:
            job.status = LectureJobStatus.FAILED
            job.error_message = "Source learning material not found."
            await db.commit()
            return "missing_material"

        opts = _parse_render_options(job.render_options)

        async def forward_event(event_type: str, data: dict[str, Any]) -> None:
            await publish_lecture_event(job_id_str, event_type, {"job_id": job_id_str, **data})

        try:
            await _update_progress(
                db,
                job,
                LectureJobStatus.PLANNING,
                15,
                f"Đang lên dàn ý và soạn nội dung theo môn '{job.subject_pack}'...",
            )
            # TODO(PR-CORE-04): Lưu bản nháp vào deck_snapshot ngay khi soạn xong chữ; chạy lại thì
            # khỏi gọi LLM.
            lesson_plan_md, deck, agent_trace = await composer.compose(
                db=db,
                material_id=material.id,
                fallback_text=material.extracted_text,
                title=job.title,
                subject_pack_id=job.subject_pack,
                include_images=job.include_images,
                language=job.language,
                on_event=forward_event,
                user_id=job.user_id,
                render_options=opts,
            )
            job.lesson_plan_md = lesson_plan_md
            job.agent_trace = agent_trace
            await db.commit()

            # TODO(PR-FLOW-04): Lần chạy slides không vẽ hình; chỗ thiếu giữ image_prompt và
            # image_hint.
            # TODO(PR-LIB-04): Slide chưa có hình tài liệu thì tìm find_matching_element trong kho,
            # lưu visual_element_id; báo số hình lấy từ kho và số khung chờ vào agent_trace, SSE.
            generated_images: dict[int, bytes] = {}
            if job.include_images:
                slides_needing_img = [s for s in deck.slides if s.image_prompt]
                if slides_needing_img:
                    await _update_progress(
                        db,
                        job,
                        LectureJobStatus.GENERATING_IMAGES,
                        52,
                        f"Đang tạo {len(slides_needing_img)} hình minh họa cho slide...",
                    )
                    sem = asyncio.Semaphore(MAX_MEDIA_CONCURRENCY)

                    # TODO(PR-PIPE-08): Chuyển sang lần chạy image: chỉ vẽ slide được chọn; hình lỗi
                    # thì hoàn riêng hình đó (khóa image_failed_refund:{job_id}). Tên file có mã
                    # hash.
                    # TODO(PR-LIB-04): Hình mới vẽ được lưu vào kho; ghi DB bằng session riêng hoặc
                    # ghi lần lượt.
                    # TODO(PR-CORE-04): Lưu checkpoint sau từng hình, chạy lại thì bỏ qua hình đã
                    # có.
                    async def gen_one(slide: SlideSpec) -> None:
                        async with sem:
                            img_bytes = await image_gen.generate_image(
                                prompt=slide.image_prompt or slide.title
                            )
                            img_key = f"lectures/{job.id}/visuals/slide_{slide.slide_number:03d}.png"
                            await storage.upload_bytes(img_key, img_bytes, content_type="image/png")
                            slide.image_url = storage.get_public_url(img_key)
                            generated_images[slide.slide_number] = img_bytes

                    await asyncio.gather(*(gen_one(s) for s in slides_needing_img))

            await _update_progress(
                db,
                job,
                LectureJobStatus.RENDERING_SLIDES,
                68,
                "Đang dựng bộ slide HTML5 và ảnh trình chiếu...",
            )
            show_citations = opts.slide.show_citations
            html_bytes = slide_renderer.render_html_deck(deck, show_citations=show_citations)
            html_key = f"lectures/{job.id}/slides/index.html"
            await storage.upload_bytes(html_key, html_bytes, content_type="text/html; charset=utf-8")

            slide_pngs: list[bytes] = []
            slide_image_keys: list[str] = []
            total_slides = len(deck.slides)
            for slide in deck.slides:
                png_bytes = slide_renderer.render_slide_png(
                    slide=slide,
                    theme=deck.theme,
                    deck_title=deck.deck_title,
                    total_slides=total_slides,
                    generated_image_bytes=generated_images.get(slide.slide_number),
                    show_citations=show_citations,
                )
                png_key = f"lectures/{job.id}/slides/slide_{slide.slide_number:03d}.png"
                await storage.upload_bytes(png_key, png_bytes, content_type="image/png")
                slide_pngs.append(png_bytes)
                slide_image_keys.append(png_key)

            # TODO(PR-FLOW-07): Chuyển phần video sang lần chạy riêng, dựng từ deck_snapshot; lưu
            # file theo ID lần chạy để video cũ còn nguyên; tính input_hash.
            if job.output_mode == LectureOutputMode.VIDEO:
                await _update_progress(
                    db,
                    job,
                    LectureJobStatus.SYNTHESIZING_AUDIO,
                    80,
                    "Đang tạo giọng đọc bài giảng...",
                )
                segments = await _synthesize_all_slides(
                    job=job,
                    deck=deck,
                    slide_pngs=slide_pngs,
                    speech_rate=opts.video.speech_rate,
                    tts=tts,
                    storage=storage,
                )

                html_bytes = slide_renderer.render_html_deck(deck, show_citations=show_citations)
                await storage.upload_bytes(html_key, html_bytes, content_type="text/html; charset=utf-8")

                await _update_progress(
                    db,
                    job,
                    LectureJobStatus.ASSEMBLING_VIDEO,
                    90,
                    f"Đang xuất video MP4 ({opts.video.resolution})...",
                )
                if settings.RENDERER_ENGINE == "remotion":
                    try:
                        mp4_bytes = await remotion.render_video(
                            deck, render_options=opts.model_dump(mode="json")
                        )
                    except Exception as remotion_err:
                        logger.warning(
                            "Remotion service failed (%s); falling back to FFmpeg.",
                            remotion_err,
                        )
                        mp4_bytes = await ffmpeg_fallback.assemble(segments)
                else:
                    mp4_bytes = await ffmpeg_fallback.assemble(segments)

                video_key = f"lectures/{job.id}/video/lecture.mp4"
                await storage.upload_bytes(video_key, mp4_bytes, content_type="video/mp4")
                job.video_key = video_key

            # TODO(PR-FLOW-04): Cất slide cũ vào deck_previous_json trong cùng giao dịch.
            # TODO(PR-FLOW-11): Khóa dòng job và kiểm tra chưa cancelled trước khi ghi kết quả.
            job.deck_json = deck.model_dump(mode="json")
            job.slide_html_key = html_key
            job.slide_image_keys = slide_image_keys
            job.status = LectureJobStatus.COMPLETED
            job.progress = 100
            await db.commit()

            await publish_lecture_event(
                job_id_str,
                "completed",
                {
                    "job_id": job_id_str,
                    "status": LectureJobStatus.COMPLETED.value,
                    "progress": 100,
                    "slide_html_url": storage.get_public_url(html_key),
                    "slide_image_urls": [storage.get_public_url(k) for k in slide_image_keys],
                    "video_url": storage.get_public_url(job.video_key) if job.video_key else None,
                },
            )
            return "completed"

        # TODO(PR-FLOW-02): Bắt cả CancelledError khi quá giờ để hoàn tiền; worker tắt chủ động để
        # ARQ chạy lại thì không hoàn.
        except Exception as exc:
            logger.exception("LectureJob %s failed", job_id_str)
            job.status = LectureJobStatus.FAILED
            job.error_message = str(exc)[:1000]
            # TODO(PR-FLOW-02): Hoàn đúng phí của lần chạy, cho mọi kind (dùng refund_failed_run
            # trong runs.py).
            if job.credit_cost > 0:
                await CreditService.refund_for_job(
                    db,
                    user_id=job.user_id,
                    lecture_job_id=job.id,
                    amount=job.credit_cost,
                    reason=f"Job '{job.title}' failed",
                )
            await db.commit()
            await publish_lecture_event(
                job_id_str,
                "failed",
                {
                    "job_id": job_id_str,
                    "status": LectureJobStatus.FAILED.value,
                    "error": job.error_message,
                },
            )
            return "failed"


# TODO(PR-FLOW-07): Bỏ hàm này; video là lần chạy riêng.
async def rerender_lecture_job(ctx: dict[str, Any], job_id_str: str) -> str:
    """Rebuilds slides, audio, and video from user edits without re-running the LLM."""
    job_id = UUID(job_id_str)
    tts = TTSService()
    slide_renderer = SlideRenderer()
    remotion = RemotionClient()
    ffmpeg_fallback = FFmpegVideoAssembler()
    storage = get_storage()

    async with AsyncSessionLocal() as db:
        job = await db.get(LectureJob, job_id)
        if not job or not job.deck_json:
            return "not_found"

        opts = _parse_render_options(job.render_options)

        try:
            deck = SlideDeckSpec.model_validate(job.deck_json)
            chosen_theme = opts.slide.theme_name or deck.theme.name
            deck.theme = resolve_theme(chosen_theme, fallback=deck.theme)
            show_citations = opts.slide.show_citations

            await _update_progress(
                db,
                job,
                LectureJobStatus.RENDERING_SLIDES,
                65,
                "Đang cập nhật lại bộ slide theo nội dung mới...",
            )
            html_bytes = slide_renderer.render_html_deck(deck, show_citations=show_citations)
            html_key = f"lectures/{job.id}/slides/index.html"
            await storage.upload_bytes(html_key, html_bytes, content_type="text/html; charset=utf-8")

            existing_images = await _download_existing_images(deck.slides)

            slide_pngs: list[bytes] = []
            slide_image_keys: list[str] = []
            total_slides = len(deck.slides)
            for slide in deck.slides:
                png_bytes = slide_renderer.render_slide_png(
                    slide=slide,
                    theme=deck.theme,
                    deck_title=deck.deck_title,
                    total_slides=total_slides,
                    generated_image_bytes=existing_images.get(slide.slide_number),
                    show_citations=show_citations,
                )
                png_key = f"lectures/{job.id}/slides/slide_{slide.slide_number:03d}.png"
                await storage.upload_bytes(png_key, png_bytes, content_type="image/png")
                slide_pngs.append(png_bytes)
                slide_image_keys.append(png_key)

            if job.output_mode == LectureOutputMode.VIDEO:
                await _update_progress(
                    db,
                    job,
                    LectureJobStatus.SYNTHESIZING_AUDIO,
                    80,
                    "Đang đọc lại phần lời giảng...",
                )
                segments = await _synthesize_all_slides(
                    job=job,
                    deck=deck,
                    slide_pngs=slide_pngs,
                    speech_rate=opts.video.speech_rate,
                    tts=tts,
                    storage=storage,
                )

                html_bytes = slide_renderer.render_html_deck(deck, show_citations=show_citations)
                await storage.upload_bytes(html_key, html_bytes, content_type="text/html; charset=utf-8")

                await _update_progress(
                    db,
                    job,
                    LectureJobStatus.ASSEMBLING_VIDEO,
                    90,
                    f"Đang xuất lại video MP4 ({opts.video.resolution})...",
                )
                if settings.RENDERER_ENGINE == "remotion":
                    try:
                        mp4_bytes = await remotion.render_video(
                            deck, render_options=opts.model_dump(mode="json")
                        )
                    except Exception:
                        mp4_bytes = await ffmpeg_fallback.assemble(segments)
                else:
                    mp4_bytes = await ffmpeg_fallback.assemble(segments)

                video_key = f"lectures/{job.id}/video/lecture.mp4"
                await storage.upload_bytes(video_key, mp4_bytes, content_type="video/mp4")
                job.video_key = video_key

            job.deck_json = deck.model_dump(mode="json")
            job.slide_html_key = html_key
            job.slide_image_keys = slide_image_keys
            job.status = LectureJobStatus.COMPLETED
            job.progress = 100
            await db.commit()

            await publish_lecture_event(
                job_id_str,
                "completed",
                {
                    "job_id": job_id_str,
                    "status": LectureJobStatus.COMPLETED.value,
                    "progress": 100,
                    "slide_html_url": storage.get_public_url(html_key),
                    "slide_image_urls": [storage.get_public_url(k) for k in slide_image_keys],
                    "video_url": storage.get_public_url(job.video_key) if job.video_key else None,
                },
            )
            return "completed"
        except Exception as exc:
            logger.exception("Re-render LectureJob %s failed", job_id_str)
            job.status = LectureJobStatus.FAILED
            job.error_message = str(exc)[:1000]
            await db.commit()
            await publish_lecture_event(
                job_id_str,
                "failed",
                {"job_id": job_id_str, "status": LectureJobStatus.FAILED.value, "error": job.error_message},
            )
            return "failed"
