"""Lời đọc: slide nào còn thiếu hoặc cũ, đọc giọng (dùng lại đoạn đã có) và nghe thử.

Giọng được lưu theo từng câu, rồi nối thành bản của cả slide. Video lấy đúng các câu đã nghe thử.
"""

import asyncio
import hashlib
import json
import logging
import math
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

from botocore.exceptions import ClientError
from fastapi import HTTPException, status
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
from app.domains.lectures.schemas import ConflictDetail, SceneAudio, SentenceAudio
from app.domains.lectures.source import (
    audio_hash,
    narration_source_hash,
    scene_audio_hash,
    slide_sentences,
)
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
from app.media.wav import cut_sentences, join_sentences

logger = logging.getLogger(__name__)

MIME_TYPES = {"wav": "audio/wav", "mp3": "audio/mpeg"}
# Số yêu cầu kiểm tra kho file chạy cùng lúc khi tra giọng đọc của cả bài.
AUDIO_LOOKUP_CONCURRENCY = 8
# Khoảng nghỉ giữa hai câu ở tốc độ 1.0, giống tts_worker.
SENTENCE_PAUSE_SEC = 0.5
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
    slide.audio_hash = scene_audio_hash(
        slide,
        voice=voice,
        language=language,
        speech_rate=speech_rate,
        pronunciations=pronunciations,
    )
    return f"lectures/{lecture_id}/audio/{slide.audio_hash}"


@dataclass(frozen=True)
class Sentence:
    """Một câu của lời đọc và nơi lưu giọng của nó (chưa có đuôi file)."""

    text: str
    base: str


def _sentences_of(
    lecture_id: UUID, slide: SlideSpec, scene_base: str, **options: Any
) -> list[Sentence]:
    """Các câu của slide. Slide chỉ có một câu thì bản của câu chính là bản của slide."""
    # Lời đọc chỉ có ký hiệu bị bỏ khi chuẩn hóa thì không có câu nào: để máy đọc tự báo lỗi.
    texts = slide_sentences(slide, options["language"]) or [slide.narration_script]
    if len(texts) == 1:
        return [Sentence(texts[0], scene_base)]
    sentences = []
    for text in texts:
        name = audio_hash(text, **options)
        if take := slide.voice_takes.get(name, 0):
            name = audio_hash(text, **options, takes=[take])
        sentences.append(Sentence(text, f"lectures/{lecture_id}/audio/{name}"))
    return sentences


async def _read_aloud(
    text: str,
    slide: SlideSpec,
    *,
    voice: str,
    language: str,
    speech_rate: float,
    pronunciations: Sequence[PronunciationEntry] = (),
    sentences: list[str] | None = None,
) -> Voice:
    """Gọi TTS. Âm thanh hỏng thì ném lỗi ở đây, trước khi ai kịp lưu nó."""
    share = min(1.0, len(text) / max(1, len(slide.narration_script)))
    speech = await TTSService().synthesize(
        text=text,
        voice=voice,
        language=language,
        speech_rate=speech_rate,
        fallback_duration_sec=slide.estimated_duration_sec * share,
        rewrite=make_pronunciation_rewriter(pronunciations),
        **({"sentences": sentences} if sentences else {}),
    )
    return Voice(speech.data, speech.ext, await audio_duration_sec(speech.data), speech.captions)


@dataclass
class Reading:
    """Giọng của các câu cần nghe: câu lấy từ kho và câu vừa đọc."""

    sentences: list[Sentence]
    clips: dict[str, Voice] = field(default_factory=dict)  # theo Sentence.base
    fresh: set[str] = field(default_factory=set)  # câu vừa đọc, chưa lưu
    whole: Voice | None = None  # bản đọc liền một lần của tất cả các câu

    @property
    def missing(self) -> list[Sentence]:
        """Câu chưa có giọng; câu lặp lại chỉ tính một lần."""
        found = {s.base: s for s in self.sentences if s.base not in self.clips}
        return list(found.values())

    def add(self, sentence: Sentence, data: bytes, ext: str, duration_sec: float) -> None:
        captions = [Caption(text=sentence.text, start=0.0, end=duration_sec)]
        self.clips[sentence.base] = Voice(data, ext, duration_sec, captions)
        self.fresh.add(sentence.base)


async def _load_clips(storage: StorageProvider, reading: Reading) -> None:
    """Lấy các câu còn thiếu từ kho file, câu nào chưa có thì bỏ qua."""
    semaphore = asyncio.Semaphore(AUDIO_LOOKUP_CONCURRENCY)

    async def load(sentence: Sentence) -> None:
        async with semaphore:
            stored = await _stored_voice(storage, sentence.base)
        if stored:
            reading.clips[sentence.base] = stored

    # Chờ hết rồi mới ném lỗi, để không còn việc chạy ngầm sửa `reading` sau đó.
    results = await asyncio.gather(
        *(load(sentence) for sentence in reading.missing), return_exceptions=True
    )
    for error in results:
        if isinstance(error, BaseException):
            raise error


async def _read_missing(reading: Reading, slide: SlideSpec, **options: Any) -> None:
    """Đọc các câu chưa có giọng, cố gắng gộp trong một lần gọi TTS."""
    if len(reading.sentences) == 1:
        [sentence] = reading.sentences
        reading.whole = await _read_aloud(sentence.text, slide, **options)
        reading.clips[sentence.base] = reading.whole
        reading.fresh.add(sentence.base)
        return

    missing = reading.missing
    if len(missing) > 1:
        everything = not reading.clips
        asked = reading.sentences if everything else missing
        texts = [sentence.text for sentence in asked]
        spoken = await _read_aloud(
            slide.narration_script if everything else " ".join(texts),
            slide,
            sentences=None if everything else texts,
            **options,
        )
        if everything:
            reading.whole = spoken
        if pieces := cut_sentences(spoken.data, spoken.captions, len(asked)):
            for sentence, data in zip(asked, pieces, strict=True):
                reading.add(sentence, data, "wav", await audio_duration_sec(data))
            return
        if everything:
            return  # TTS không trả mốc: chỉ có bản cả slide, chưa có bản từng câu
    for sentence in missing:
        spoken = await _read_aloud(sentence.text, slide, **options)
        reading.add(sentence, spoken.data, spoken.ext, spoken.duration_sec)


async def _joined(reading: Reading, speech_rate: float) -> Voice:
    """Bản nối các câu theo thứ tự, hoặc bản đọc liền nếu có."""
    if reading.whole:
        return reading.whole
    clips = [reading.clips[sentence.base] for sentence in reading.sentences]
    if len(clips) == 1:
        return clips[0]
    data, spans = await join_sentences(
        [clip.data for clip in clips], pause_sec=SENTENCE_PAUSE_SEC / speech_rate
    )
    captions = [
        Caption(text=sentence.text, start=start, end=end)
        for sentence, (start, end) in zip(reading.sentences, spans, strict=True)
    ]
    return Voice(data, "wav", spans[-1][1], captions)


async def _save_reading(
    storage: StorageProvider, target: str, reading: Reading, speech_rate: float
) -> tuple[str, Voice]:
    """Lưu các câu vừa đọc, rồi mới lưu bản nối ở `target`. Trả key và bản nối."""
    spoken = await _joined(reading, speech_rate)
    semaphore = asyncio.Semaphore(AUDIO_LOOKUP_CONCURRENCY)

    async def save(base: str) -> None:
        async with semaphore:
            await _save_voice(storage, base, reading.clips[base])

    await asyncio.gather(*(save(base) for base in reading.fresh if base != target))
    # Lưu sau cùng: có bản nối thì chắc chắn mọi câu của nó đã được lưu.
    return await _save_voice(storage, target, spoken), spoken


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


@dataclass(frozen=True)
class _SceneLookup:
    """Kết quả tra kho của một slide."""

    scene: tuple[str, float, list[Caption] | None] | None = None  # key, độ dài, phụ đề
    texts: list[str] = field(default_factory=list)
    spans: list[tuple[str, float, float] | None] = field(default_factory=list)  # key, đầu, cuối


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

    async def lookup(base: str) -> tuple[str, float, list[Caption] | None] | None:
        async with semaphore:
            return await _lookup_scene_audio(storage, base)

    async def lookup_slide(slide: SlideSpec) -> _SceneLookup:
        if not slide.narration_script.strip():
            return _SceneLookup()
        options: dict[str, Any] = {
            "voice": voice,
            "language": language,
            "speech_rate": speech_rate,
            "pronunciations": pronunciations,
        }
        base = _audio_base(lecture_id, slide, **options)
        sentences = _sentences_of(lecture_id, slide, base, **options)
        scene = await lookup(base)
        spans: list[tuple[str, float, float] | None]
        if scene and len(sentences) == 1:
            spans = [(scene[0], 0.0, scene[1])]
        elif scene and scene[2] and len(scene[2]) == len(sentences):
            # Đủ mốc thì phát từng câu ngay trong bản cả slide, khỏi tra thêm từng file.
            spans = [(scene[0], caption.start, caption.end) for caption in scene[2]]
        elif len(sentences) == 1:
            spans = [None]
        else:
            clips = await asyncio.gather(*(lookup(sentence.base) for sentence in sentences))
            spans = [(clip[0], 0.0, clip[1]) if clip else None for clip in clips]
        return _SceneLookup(scene, [s.text for s in sentences], spans)

    try:
        found = await asyncio.gather(*(lookup_slide(slide) for slide in deck.slides))
        keys = {item.scene[0] for item in found if item.scene}
        keys |= {span[0] for item in found for span in item.spans if span}
        signed_urls = await storage.get_signed_urls(keys)
    except Exception as error:
        logger.exception("Could not inspect stored narration for lecture %s", lecture_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không kiểm tra được giọng đọc đã lưu, bạn thử lại sau.",
        ) from error

    scenes = []
    for slide, item in zip(deck.slides, found, strict=True):
        scene = SceneAudio(slide_id=slide.slide_id)
        if item.scene:
            key, scene.duration_sec, scene.captions = item.scene
            scene.audio_url = signed_urls[key]
        scene.sentences = [
            SentenceAudio(text=text, audio_url=signed_urls[span[0]], start=span[1], end=span[2])
            if span
            else SentenceAudio(text=text)
            for text, span in zip(item.texts, item.spans, strict=True)
        ]
        scenes.append(scene)
    return scenes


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
    """Đọc lời của một slide. Câu đã đọc thì lấy lại, chỉ gọi TTS cho câu còn thiếu.

    `before_tts` được gọi ngay trước khi gọi TTS, không gọi khi mọi câu đã có sẵn.

    Ghi audio_key và audio_hash vào `slide`. TTS trả âm thanh hỏng thì ném lỗi và không lưu.
    """
    storage = get_private_storage()
    options: dict[str, Any] = {
        "voice": voice,
        "language": language,
        "speech_rate": speech_rate,
        "pronunciations": pronunciations,
    }
    base = _audio_base(lecture_id, slide, **options)
    reading = Reading(_sentences_of(lecture_id, slide, base, **options))
    try:
        if stored := await _stored_voice(storage, base):
            slide.audio_key = f"{base}.{stored.ext}"
            return stored
        if len(reading.sentences) > 1:
            await _load_clips(storage, reading)
    except ClientError:
        # Phí video không dựa vào file này, nên đọc lại một đoạn còn hơn hỏng cả video.
        logger.warning("Could not load stored narration %s", base, exc_info=True)
    if reading.missing:
        if before_tts:
            await before_tts()
        await _read_missing(reading, slide, **options)
    slide.audio_key, spoken = await _save_reading(storage, base, reading, speech_rate)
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
    sentence: str | None = None,
    reread: bool = False,
) -> str:
    """Nghe thử một slide hoặc một câu của nó, trả URL âm thanh. Có commit.

    Mọi câu cần nghe đã có giọng thì miễn phí. Phải đọc mới thì tính một lượt, dù đọc mấy câu.
    `reread` tạo giọng mới cho `sentence` dù đã có.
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
    if sentence is not None:
        # Bỏ qua khác biệt về khoảng trắng: web gộp xuống dòng khi hiện từng câu.
        texts = {" ".join(text.split()): text for text in slide_sentences(slide, lecture.language)}
        sentence = texts.get(" ".join(sentence.split()))
        if sentence is None:
            raise _conflict(
                "sentence_not_found", "Câu này không còn trong lời đọc.", slide.slide_id
            )
    take: Take | None = None
    if reread and sentence is not None:
        first_hash = audio_hash(sentence, **options)
        take = Take(
            lecture.id, slide.slide_id, first_hash, slide.voice_takes.get(first_hash, 0) + 1
        )
        slide = slide.model_copy(
            update={"voice_takes": slide.voice_takes | {first_hash: take.number}}
        )
    target = _audio_base(lecture.id, slide, **options)
    reading = Reading(_sentences_of(lecture.id, slide, target, **options))
    if sentence is not None:
        reading.sentences = [s for s in reading.sentences if s.text == sentence][:1]
        target = reading.sentences[0].base
    user = await db.get_one(User, user_id)
    # Trả kết nối về pool trước khi chờ kho file và TTS (có thể mất vài phút khi GPU khởi động nguội).
    await db.commit()
    try:
        stored = await _stored_voice(storage, target)
        if stored is None and len(reading.sentences) > 1:
            await _load_clips(storage, reading)
        if stored and take is None:
            audio_key = f"{target}.{stored.ext}"
        elif stored is None and not reading.missing:
            audio_key, _ = await _save_reading(storage, target, reading, speech_rate)
        else:
            if stored is None:
                await before_tts()
                _preview_cost(user, expected_cost)  # phí đổi, thiếu credit thì báo trước khi gọi TTS
                await _read_missing(reading, slide, **options)
            audio_key = await _charge_and_save(
                db, user_id, target, reading, speech_rate, expected_cost, take
            )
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


@dataclass(frozen=True)
class Take:
    """Một lần cho đọc lại câu: lần thứ mấy, của câu nào."""

    lecture_id: UUID
    slide_id: str
    sentence_hash: str
    number: int


def _conflict(
    code: Literal["sentence_not_found", "version_conflict"], message: str, slide_id: str
) -> HTTPException:
    # Không dùng conflict của runs.py vì runs.py đã import file này.
    detail = ConflictDetail(code=code, message=message, slide_ids=[slide_id])
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail.model_dump())


async def _record_take(db: AsyncSession, take: Take) -> None:
    """Ghi số lần đọc lại vào slide. Không tăng content_version vì chữ không đổi. Bên gọi commit."""
    # FOR NO KEY UPDATE: start_run giữ user rồi thêm job trỏ tới bài giảng, khóa mạnh hơn thì hai
    # bên chờ nhau. Khóa bài trước user, như finish_run.
    lecture = await db.scalar(
        select(Lecture)
        .where(Lecture.id == take.lecture_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    slides = (lecture.deck_json or {}).get("slides", []) if lecture else []
    if not any(slide.get("slide_id") == take.slide_id for slide in slides):
        raise _conflict(
            "version_conflict", "Slide này vừa bị thay hoặc xóa. Hãy tải lại bài.", take.slide_id
        )

    def with_take(slide: dict[str, Any]) -> dict[str, Any]:
        takes = slide.get("voice_takes") or {}
        number = max(take.number, takes.get(take.sentence_hash, 0))
        return slide | {"voice_takes": takes | {take.sentence_hash: number}}

    lecture.deck_json = lecture.deck_json | {
        "slides": [
            with_take(slide) if slide.get("slide_id") == take.slide_id else slide
            for slide in slides
        ]
    }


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
    db: AsyncSession,
    user_id: UUID,
    target: str,
    reading: Reading,
    speech_rate: float,
    expected_cost: int | None,
    take: Take | None,
) -> str:
    """Tính một lượt rồi lưu các câu vừa đọc, trả key. Bên gọi commit.

    File ở `target` chính là dấu "đã tính". Khóa dòng user rồi mới xem lại kho, nên hai yêu cầu
    cùng lúc cho một đoạn thì yêu cầu sau thấy file của yêu cầu trước và không bị tính nữa.
    """
    if take is not None:
        await _record_take(db, take)
    user = await db.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    storage = get_private_storage()
    async with asyncio.timeout(SAVE_PREVIEW_TIMEOUT_SEC):
        if stored := await _stored_voice(storage, target):
            return f"{target}.{stored.ext}"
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
        audio_key, _ = await _save_reading(storage, target, reading, speech_rate)
        return audio_key
