"""Lời đọc: slide nào còn thiếu hoặc cũ, đọc giọng (dùng lại đoạn đã có) và nghe thử."""

import asyncio
import hashlib
import json
import logging
import math
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from botocore.exceptions import ClientError
from fastapi import HTTPException, status
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.storage import StorageProvider, get_private_storage, is_missing_key
from app.domains.auth.models import User
from app.domains.credits.daily_quota import add_use
from app.domains.credits.models import CreditTransactionType
from app.domains.credits.service import CreditService
from app.domains.lectures.models import Lecture
from app.domains.lectures.pricing import (
    check_expected_cost,
    cost_within_quota,
    free_previews_left,
)
from app.domains.lectures.schemas import SceneAudio
from app.domains.lectures.source import narration_source_hash, rewritten_spoken_sentences
from app.domains.pronunciations.service import load_user_pronunciations
from app.domains.pronunciations.text import (
    PronunciationEntry,
    contains_term,
    make_pronunciation_rewriter,
    override_pronunciations,
)
from app.media.captions import split_sentences
from app.media.slide_spec import Caption, SlideDeckSpec, SlideSpec
from app.media.tts import TTSService, audio_duration_sec
from app.media.tts_normalizer import normalize_for_tts

logger = logging.getLogger(__name__)

MIME_TYPES = {"wav": "audio/wav", "mp3": "audio/mpeg"}
# Số yêu cầu kiểm tra kho file chạy cùng lúc khi tra giọng đọc của cả bài.
AUDIO_LOOKUP_CONCURRENCY = 8
# Thời gian tối đa để kiểm tra và lưu một đoạn nghe thử trong lúc giữ khóa dòng user.
SAVE_PREVIEW_TIMEOUT_SEC = 30
_CAPTIONS_LIST = TypeAdapter(list[Caption])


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


def audio_hash(
    text: str,
    *,
    voice: str,
    language: str,
    speech_rate: float,
    pronunciations: Sequence[PronunciationEntry] = (),
) -> str:
    """Hai lần đọc cùng mã thì nghe giống nhau, nên dùng lại được file cũ."""
    # Có chế độ giả lập để bật model thật thì không dùng lại tiếng "bíp" cũ.
    value: list[Any] = [
        normalize_for_tts(text, language),
        voice,
        language,
        round(speech_rate, 2),
        settings.TTS_MOCK_MODE,
    ]
    if rewritten := rewritten_spoken_sentences(text, language, pronunciations):
        value.append(rewritten)
    return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode()).hexdigest()[:32]


@dataclass(frozen=True)
class Voice:
    """Âm thanh lời đọc của một slide, đã chắc là nghe được."""

    data: bytes
    ext: str
    duration_sec: float
    captions: list[Caption] | None = None


async def _stored_captions(
    storage: StorageProvider, base: str, audio_data: bytes
) -> list[Caption] | None:
    """Đọc file phụ đề đi kèm âm thanh. Thiếu, hỏng, sai mã hay kho lỗi thì trả None."""
    key = f"{base}.captions.json"
    try:
        raw_bytes = await storage.download_bytes(key)
    except FileNotFoundError:
        return None
    except ClientError as error:
        if not is_missing_key(error):
            logger.warning("Could not load captions %s", key, exc_info=True)
        return None
    except Exception:
        logger.warning("Could not load captions %s", key, exc_info=True)
        return None

    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        logger.warning("Stored captions %s is not valid JSON", key)
        return None

    if not isinstance(payload, dict):
        logger.warning("Stored captions %s is not a JSON object", key)
        return None
    expected_sha = hashlib.sha256(audio_data).hexdigest()
    if payload.get("audio_sha256") != expected_sha:
        logger.warning("Stored captions %s does not match audio sha256", key)
        return None
    try:
        captions = _CAPTIONS_LIST.validate_python(payload.get("captions"))
    except ValidationError:
        logger.warning("Stored captions %s failed validation", key)
        return None
    return captions or None


async def _stored_voice(storage: StorageProvider, base: str) -> Voice | None:
    """Đoạn đã lưu, None nếu chưa có hoặc file hỏng. Kho lỗi thì ném lỗi, không coi là chưa có."""
    for ext in MIME_TYPES:
        try:
            data = await storage.download_bytes(f"{base}.{ext}")
        except FileNotFoundError:
            continue
        except ClientError as error:
            if is_missing_key(error):
                continue
            raise
        try:
            duration_sec = await audio_duration_sec(data)
        except RuntimeError:
            logger.warning("Stored narration %s.%s is unreadable", base, ext, exc_info=True)
            continue
        captions = await _stored_captions(storage, base, data)
        return Voice(data, ext, duration_sec, captions)
    return None


def _audio_base(
    lecture_id: UUID,
    slide: SlideSpec,
    *,
    voice: str,
    language: str,
    speech_rate: float,
    pronunciations: Sequence[PronunciationEntry] = (),
) -> str:
    """Ghi audio_hash vào `slide`, trả đường dẫn lưu âm thanh (chưa có đuôi file)."""
    slide.audio_hash = audio_hash(
        slide.narration_script,
        voice=voice,
        language=language,
        speech_rate=speech_rate,
        pronunciations=pronunciations,
    )
    return f"lectures/{lecture_id}/audio/{slide.audio_hash}"


async def _read_aloud(
    slide: SlideSpec,
    *,
    voice: str,
    language: str,
    speech_rate: float,
    pronunciations: Sequence[PronunciationEntry] = (),
) -> Voice:
    """Gọi TTS. Âm thanh hỏng thì ném lỗi ở đây, trước khi ai kịp lưu nó."""
    speech = await TTSService().synthesize(
        text=slide.narration_script,
        voice=voice,
        language=language,
        speech_rate=speech_rate,
        fallback_duration_sec=slide.estimated_duration_sec,
        rewrite=make_pronunciation_rewriter(pronunciations),
    )
    return Voice(speech.data, speech.ext, await audio_duration_sec(speech.data), speech.captions)


async def _save_voice(storage: StorageProvider, base: str, spoken: Voice) -> str:
    captions_key = f"{base}.captions.json"
    payload = {
        "audio_sha256": hashlib.sha256(spoken.data).hexdigest(),
        "duration_sec": spoken.duration_sec,
        "ext": spoken.ext,
        "captions": [caption.model_dump(mode="json") for caption in spoken.captions]
        if spoken.captions
        else [],
    }
    try:
        await storage.upload_bytes(
            captions_key,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            content_type="application/json",
        )
    except Exception:
        logger.warning("Could not save captions %s", captions_key, exc_info=True)
    return await storage.upload_bytes(
        f"{base}.{spoken.ext}",
        spoken.data,
        content_type=MIME_TYPES.get(spoken.ext, "application/octet-stream"),
    )


def _parse_audio_meta(raw_bytes: bytes) -> tuple[float, str, list[Caption] | None] | None:
    """Đọc thời lượng, đuôi file và phụ đề từ file nhỏ cạnh âm thanh."""
    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    duration_sec = payload.get("duration_sec")
    if (
        isinstance(duration_sec, bool)
        or not isinstance(duration_sec, int | float)
        or not math.isfinite(duration_sec)
        or duration_sec <= 0
    ):
        return None
    ext = payload.get("ext")
    if not isinstance(ext, str) or ext not in MIME_TYPES:
        return None
    raw_captions = payload.get("captions")
    captions: list[Caption] | None = None
    if raw_captions:
        try:
            captions = _CAPTIONS_LIST.validate_python(raw_captions) or None
        except ValidationError:
            captions = None
    return float(duration_sec), ext, captions


async def _lookup_scene_audio(
    storage: StorageProvider, base: str
) -> tuple[str, float, list[Caption] | None] | None:
    """Tra giọng đã lưu của một slide; ưu tiên đọc file nhỏ để không tải cả file âm thanh."""
    raw_bytes: bytes | None = None
    try:
        raw_bytes = await storage.download_bytes(f"{base}.captions.json")
    except FileNotFoundError:
        raw_bytes = None
    except ClientError as error:
        if is_missing_key(error):
            raw_bytes = None
        else:
            raise

    if raw_bytes is not None:
        meta = _parse_audio_meta(raw_bytes)
        if meta is not None:
            duration_sec, ext, captions = meta
            audio_key = f"{base}.{ext}"
            if not await storage.exists(audio_key):
                return None
            return audio_key, duration_sec, captions

    stored = await _stored_voice(storage, base)
    if stored is None:
        return None
    return f"{base}.{stored.ext}", stored.duration_sec, stored.captions


async def list_scene_audio(
    db: AsyncSession,
    lecture: Lecture,
    deck: SlideDeckSpec,
    *,
    voice: str,
    speech_rate: float,
) -> list[SceneAudio]:
    """Liệt kê giọng đọc đã lưu cho từng slide mà không gọi TTS hay ghi dữ liệu."""
    pronunciations = await load_user_pronunciations(db, lecture.user_id)
    lecture_id = lecture.id
    language = lecture.language
    # Trả kết nối DB về pool trước khi chờ kho file.
    await db.commit()

    storage = get_private_storage()
    semaphore = asyncio.Semaphore(AUDIO_LOOKUP_CONCURRENCY)

    async def lookup_slide(slide: SlideSpec) -> tuple[str, float, list[Caption] | None] | None:
        if not slide.narration_script.strip():
            return None
        base = _audio_base(
            lecture_id,
            slide,
            voice=voice,
            language=language,
            speech_rate=speech_rate,
            pronunciations=pronunciations,
        )
        async with semaphore:
            return await _lookup_scene_audio(storage, base)

    try:
        found = await asyncio.gather(*(lookup_slide(slide) for slide in deck.slides))
        keys = [item[0] for item in found if item is not None]
        signed_urls = await storage.get_signed_urls(keys)
    except Exception as error:
        logger.exception("Could not inspect stored narration for lecture %s", lecture_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không kiểm tra được giọng đọc đã lưu, bạn thử lại sau.",
        ) from error

    return [
        SceneAudio(
            slide_id=slide.slide_id,
            audio_url=signed_urls[item[0]],
            duration_sec=item[1],
            captions=item[2],
        )
        if item is not None
        else SceneAudio(slide_id=slide.slide_id)
        for slide, item in zip(deck.slides, found, strict=True)
    ]


async def voice_slide(
    lecture_id: UUID,
    slide: SlideSpec,
    *,
    voice: str,
    language: str,
    speech_rate: float,
    before_tts: Callable[[], Awaitable[None]] | None = None,
    pronunciations: Sequence[PronunciationEntry] = (),
) -> Voice:
    """Đọc lời của một slide. Đoạn đã đọc thì lấy lại, không gọi TTS.

    `before_tts` được gọi ngay trước khi gọi TTS, không gọi khi lấy lại đoạn đã lưu.

    Ghi audio_key và audio_hash vào `slide`. TTS trả âm thanh hỏng thì ném lỗi và không lưu.
    """
    storage = get_private_storage()
    base = _audio_base(
        lecture_id,
        slide,
        voice=voice,
        language=language,
        speech_rate=speech_rate,
        pronunciations=pronunciations,
    )
    try:
        stored = await _stored_voice(storage, base)
    except ClientError:
        # Phí video không dựa vào file này, nên đọc lại một đoạn còn hơn hỏng cả video.
        logger.warning("Could not load stored narration %s", base, exc_info=True)
        stored = None
    if stored:
        slide.audio_key = f"{base}.{stored.ext}"
        return stored
    if before_tts:
        await before_tts()
    spoken = await _read_aloud(
        slide,
        voice=voice,
        language=language,
        speech_rate=speech_rate,
        pronunciations=pronunciations,
    )
    slide.audio_key = await _save_voice(storage, base, spoken)
    return spoken


def first_sentence_with_term(script: str, term: str) -> str | None:
    """Câu đầu tiên (tách đúng theo cách gửi TTS) có chứa `term`, hoặc None nếu không khớp."""
    for sentence in split_sentences(script):
        if contains_term(sentence, term):
            return sentence
    return None


async def preview(
    db: AsyncSession,
    lecture: Lecture,
    slide: SlideSpec,
    *,
    voice: str,
    speech_rate: float,
    expected_cost: int | None,
    before_tts: Callable[[], Awaitable[None]],
    trial: PronunciationEntry | None = None,
) -> str:
    """Nghe thử một slide, trả URL âm thanh. Đoạn đã có thì luôn miễn phí. Có commit.

    `before_tts` chỉ được gọi khi phải đọc mới, để bên gọi chặn được trước khi gọi TTS.
    """
    storage, user_id = get_private_storage(), lecture.user_id
    pronunciations = await load_user_pronunciations(db, user_id)
    if trial is not None:
        pronunciations = override_pronunciations(pronunciations, trial)
    options: dict[str, Any] = {
        "voice": voice,
        "language": lecture.language,
        "speech_rate": speech_rate,
        "pronunciations": pronunciations,
    }
    base = _audio_base(lecture.id, slide, **options)
    user = await db.get_one(User, user_id)
    # Trả kết nối về pool trước khi chờ kho file và TTS (có thể mất vài phút khi GPU khởi động nguội).
    await db.commit()
    try:
        if stored := await _stored_voice(storage, base):
            return await storage.get_signed_url(f"{base}.{stored.ext}")
        await before_tts()
        _preview_cost(user, expected_cost)  # phí đổi, thiếu credit thì báo trước khi gọi TTS
        spoken = await _read_aloud(slide, **options)
        audio_key = await _charge_and_save(db, user_id, base, spoken, expected_cost)
    except HTTPException:
        raise
    except Exception as error:
        await db.rollback()
        logger.exception("Could not voice slide %s", slide.slide_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chưa đọc được giọng, bạn thử lại sau. Bạn không bị trừ credit hay lượt.",
        ) from error
    await db.commit()
    return await storage.get_signed_url(audio_key)


def _preview_cost(user: User, expected_cost: int | None) -> int:
    """Phí của một lượt đọc mới. Khác số giáo viên đã đồng ý thì ném 409, thiếu credit thì 402."""
    cost = cost_within_quota(free_previews_left(user))
    check_expected_cost(cost, expected_cost)
    if user.credit_balance < cost:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Hết lượt nghe thử miễn phí hôm nay và không đủ credit.",
        )
    return cost


async def _charge_and_save(
    db: AsyncSession, user_id: UUID, base: str, spoken: Voice, expected_cost: int | None
) -> str:
    """Tính một lượt rồi lưu đoạn vừa đọc, trả key. Bên gọi commit.

    File đã lưu chính là dấu "đã tính". Khóa dòng user rồi mới xem lại kho, nên hai yêu cầu cùng
    lúc cho một đoạn thì yêu cầu sau thấy file của yêu cầu trước và không bị tính nữa.
    """
    user = await db.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    storage = get_private_storage()
    async with asyncio.timeout(SAVE_PREVIEW_TIMEOUT_SEC):
        if stored := await _stored_voice(storage, base):
            return f"{base}.{stored.ext}"
        # Lượt nghe khác vừa dùng hết phần miễn phí thì báo giá mới, chịu bỏ đoạn vừa đọc.
        cost = _preview_cost(user, expected_cost)
        if cost > 0:
            await CreditService.adjust_credits(
                db,
                user_id=user_id,
                amount=-cost,
                tx_type=CreditTransactionType.JOB_CHARGE,
                description="Nghe thử lời đọc",
            )
        user.daily_preview_count, user.preview_quota_date = add_use(
            user.daily_preview_count, user.preview_quota_date
        )
        # Lưu sau cùng: trừ credit lỗi thì chưa có file, lưu lỗi thì giao dịch được hủy.
        return await _save_voice(storage, base, spoken)
