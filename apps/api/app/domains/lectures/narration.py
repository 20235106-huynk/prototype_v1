"""Lời đọc: slide nào còn thiếu hoặc cũ, đọc giọng (dùng lại đoạn đã có) và nghe thử."""

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from botocore.exceptions import ClientError
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.storage import StorageProvider, get_storage
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransactionType
from app.domains.credits.service import CreditService
from app.domains.lectures.models import Lecture
from app.domains.lectures.pricing import cost_within_quota, free_previews_left
from app.domains.lectures.source import narration_source_hash
from app.media.slide_spec import SlideDeckSpec, SlideSpec
from app.media.tts import TTSService, audio_duration_sec
from app.media.tts_normalizer import normalize_for_tts

logger = logging.getLogger(__name__)

MIME_TYPES = {"wav": "audio/wav", "mp3": "audio/mpeg"}


def is_stale(slide: SlideSpec) -> bool:
    """Slide đã đổi nội dung sau khi có lời đọc."""
    return bool(slide.narration_script) and (
        slide.narration_source_hash != narration_source_hash(slide)
    )


def slides_to_narrate(deck: SlideDeckSpec, overwrite_ids: set[str]) -> list[SlideSpec]:
    """Slide AI sẽ viết: còn thiếu, đã cũ, hoặc được giáo viên cho viết đè.

    Lời giáo viên sửa tay chỉ bị thay khi nằm trong `overwrite_ids`.
    """
    return [
        slide
        for slide in deck.slides
        if slide.slide_id in overwrite_ids
        or not slide.narration_script
        or (is_stale(slide) and not slide.narration_edited)
    ]


def audio_hash(text: str, *, voice: str, language: str, speech_rate: float) -> str:
    """Hai lần đọc cùng mã thì nghe giống nhau, nên dùng lại được file cũ."""
    # Có chế độ giả lập để bật model thật thì không dùng lại tiếng "bíp" cũ.
    value = [
        normalize_for_tts(text, language),
        voice,
        language,
        round(speech_rate, 2),
        settings.TTS_MOCK_MODE,
    ]
    return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode()).hexdigest()[:32]


@dataclass(frozen=True)
class Voice:
    """Âm thanh lời đọc của một slide, đã chắc là nghe được."""

    data: bytes
    ext: str
    duration_sec: float
    is_new: bool  # vừa gọi TTS, không phải lấy lại đoạn đã lưu


async def _stored_voice(storage: StorageProvider, base: str) -> Voice | None:
    for ext in MIME_TYPES:
        try:
            data = await storage.download_bytes(f"{base}.{ext}")
        except (FileNotFoundError, ClientError):
            continue  # chưa có, hoặc không tải được: đọc giọng lại
        try:
            return Voice(data, ext, await audio_duration_sec(data), is_new=False)
        except RuntimeError:
            logger.warning("Stored narration %s.%s is unreadable", base, ext, exc_info=True)
    return None


async def voice_slide(
    lecture_id: UUID, slide: SlideSpec, *, voice: str, language: str, speech_rate: float
) -> Voice:
    """Đọc lời của một slide. Đoạn đã đọc thì lấy lại, không gọi TTS.

    Ghi audio_key và audio_hash vào `slide`. TTS trả âm thanh hỏng thì ném lỗi và không lưu.
    """
    storage = get_storage()
    slide.audio_hash = audio_hash(
        slide.narration_script, voice=voice, language=language, speech_rate=speech_rate
    )
    base = f"lectures/{lecture_id}/audio/{slide.audio_hash}"
    if stored := await _stored_voice(storage, base):
        slide.audio_key = f"{base}.{stored.ext}"
        return stored
    data, ext = await TTSService().synthesize(
        text=slide.narration_script,
        voice=voice,
        language=language,
        speech_rate=speech_rate,
        fallback_duration_sec=slide.estimated_duration_sec,
    )
    # Đo trước khi lưu: file hỏng mà đã lưu thì lần thử lại nào cũng lấy đúng file đó.
    duration_sec = await audio_duration_sec(data)
    slide.audio_key = await storage.upload_bytes(
        f"{base}.{ext}", data, content_type=MIME_TYPES.get(ext, "application/octet-stream")
    )
    return Voice(data, ext, duration_sec, is_new=True)


async def preview(
    db: AsyncSession, lecture: Lecture, slide: SlideSpec, *, voice: str, speech_rate: float
) -> str:
    """Nghe thử một slide, trả URL âm thanh. Chỉ tính lượt khi đọc mới thành công. Có commit."""
    user_id, lecture_id, language = lecture.user_id, lecture.id, lecture.language
    owner = await db.get_one(User, user_id)
    if owner.credit_balance < cost_within_quota(free_previews_left(owner)):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Hết lượt nghe thử miễn phí hôm nay và không đủ credit.",
        )
    # Trả kết nối về pool trước khi chờ TTS, có thể mất vài phút khi GPU khởi động nguội.
    await db.commit()
    try:
        spoken = await voice_slide(
            lecture_id, slide, voice=voice, language=language, speech_rate=speech_rate
        )
    except Exception as error:
        logger.exception("Could not voice slide %s", slide.slide_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chưa đọc được giọng, bạn thử lại sau. Bạn không bị trừ credit hay lượt.",
        ) from error
    if spoken.is_new:
        await _count_preview(db, user_id)
    return get_storage().get_public_url(slide.audio_key)


async def _count_preview(db: AsyncSession, user_id: UUID) -> None:
    user = await db.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    cost = cost_within_quota(free_previews_left(user))
    if cost > 0:
        await CreditService.adjust_credits(
            db,
            user_id=user_id,
            amount=-cost,
            tx_type=CreditTransactionType.JOB_CHARGE,
            description="Nghe thử lời đọc",
        )
    today = datetime.now(UTC).date()
    if user.preview_quota_date != today:
        user.preview_quota_date, user.daily_preview_count = today, 0
    user.daily_preview_count += 1
    await db.commit()
