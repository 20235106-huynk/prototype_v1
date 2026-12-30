"""Phần tài liệu của một bài, và dấu vết nguồn để biết dàn ý hay slide đã cũ."""

import hashlib
import json
import unicodedata
from collections.abc import Sequence
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import OutlineSection, RenderOptions
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import LearningMaterial, MaterialSection
from app.domains.pronunciations.text import PronunciationEntry, make_pronunciation_rewriter
from app.media.captions import sentences_for_tts
from app.media.slide_spec import (
    DEFAULT_PAUSE_SEC,
    SlideDeckSpec,
    SlideSpec,
    effective_pause_sec,
    video_slides,
    visible_elements,
    visible_text,
)
from app.media.tts_normalizer import normalize_for_tts


async def lesson_sections(db: AsyncSession, lecture: Lecture) -> list[MaterialSection]:
    """Các mục đã đọc trong khoảng trang của bài."""
    if lecture.material_id is None:
        return []
    return await MaterialIndexer().list_sections(
        db,
        lecture.material_id,
        page_start=lecture.source_page_start,
        page_end=lecture.source_page_end,
    )


async def unsectioned_text(db: AsyncSession, lecture: Lecture) -> str:
    """Phần đầu văn bản, dùng khi tài liệu chưa chia mục.

    Bài chỉ chọn vài trang thì để trống, vì không biết chữ nào thuộc trang nào.
    """
    if lecture.material_id is None or lecture.source_page_start is not None:
        return ""
    material = await db.get(LearningMaterial, lecture.material_id)
    return material.extracted_text[:12000] if material else ""


def _digest(value: Any) -> str:
    text = json.dumps(value, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def outline_source_hash(lecture: Lecture) -> str:
    """Đổi một trong các thông tin này thì dàn ý có thể cần làm lại."""
    options = RenderOptions.model_validate(lecture.render_options or {})
    payload: dict[str, Any] = {
        "title": lecture.title,
        "grade_level": lecture.grade_level,
        "duration_minutes": lecture.duration_minutes,
        "teaching_goals": lecture.teaching_goals,
        "objectives": lecture.objectives,
        "subject_pack": lecture.subject_pack,
        "language": lecture.language,
        "material_id": str(lecture.material_id),
        "pages": [lecture.source_page_start, lecture.source_page_end],
        "target_slide_count": options.slide.target_slide_count,
    }
    if lecture.lesson_type_id:
        payload["lesson_type_id"] = lecture.lesson_type_id
    if lecture.activity_minutes:
        payload["activity_minutes"] = lecture.activity_minutes
    if lecture.ability_level and lecture.ability_level != "standard":
        payload["ability_level"] = lecture.ability_level
    if lecture.pack_options:
        payload["pack_options"] = lecture.pack_options
    return _digest(payload)


def slides_source_hash(outline_json: list[dict[str, Any]]) -> str:
    # Chuẩn hóa để trường để trống và trường vắng mặt cho cùng một hash.
    return _digest([OutlineSection.model_validate(s).model_dump() for s in outline_json])


def rewritten_spoken_sentences(
    script: str,
    language: str = "vi",
    pronunciations: Sequence[PronunciationEntry] = (),
) -> list[str] | None:
    """Danh sách câu sau khi áp cách đọc, hoặc None nếu không làm đổi chữ nào."""
    rewriter = make_pronunciation_rewriter(pronunciations)
    if rewriter is None:
        return None
    base_pairs = sentences_for_tts(script, language)
    if not base_pairs:
        return None
    rewritten_pairs = sentences_for_tts(script, language, rewrite=rewriter)
    base_spoken = [unicodedata.normalize("NFC", spoken) for _, spoken in base_pairs]
    rewritten_spoken = [unicodedata.normalize("NFC", spoken) for _, spoken in rewritten_pairs]
    if rewritten_spoken == base_spoken:
        return None
    return rewritten_spoken


def audio_hash(
    text: str,
    *,
    voice: str,
    language: str,
    speech_rate: float,
    pronunciations: Sequence[PronunciationEntry] = (),
    takes: Sequence[int] = (),
) -> str:
    """Hai lần đọc cùng mã thì nghe giống nhau, nên dùng lại được file cũ.

    `takes` là số lần đọc lại từng câu; toàn 0 thì mã không đổi.
    """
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
    if any(takes):
        value.append({"takes": list(takes)})
    return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode()).hexdigest()[:32]


def slide_sentences(slide: SlideSpec, language: str) -> list[str]:
    """Các câu của lời đọc, đúng như lúc gửi máy đọc."""
    return [raw for raw, _ in sentences_for_tts(slide.narration_script, language)]


def sentence_takes(
    slide: SlideSpec,
    *,
    voice: str,
    language: str,
    speech_rate: float,
    pronunciations: Sequence[PronunciationEntry] = (),
) -> list[int]:
    """Số lần đọc lại từng câu với giọng này. Slide chưa đọc lại câu nào thì trả danh sách rỗng."""
    if not slide.voice_takes:
        return []
    return [
        slide.voice_takes.get(
            audio_hash(
                sentence,
                voice=voice,
                language=language,
                speech_rate=speech_rate,
                pronunciations=pronunciations,
            ),
            0,
        )
        for sentence in slide_sentences(slide, language)
    ]


def scene_audio_hash(
    slide: SlideSpec,
    *,
    voice: str,
    language: str,
    speech_rate: float,
    pronunciations: Sequence[PronunciationEntry] = (),
) -> str:
    """Mã giọng đọc của cả slide, gồm cả những câu đã cho đọc lại."""
    options: dict[str, Any] = {
        "voice": voice,
        "language": language,
        "speech_rate": speech_rate,
        "pronunciations": pronunciations,
    }
    return audio_hash(slide.narration_script, **options, takes=sentence_takes(slide, **options))


def video_input_hash(
    deck: SlideDeckSpec,
    options: RenderOptions,
    language: str,
    pronunciations: Sequence[PronunciationEntry] = (),
) -> str:
    """Dấu vết của mọi thứ thấy và nghe được trong video; khác đi thì video đã cũ.

    Không gồm ghi chú đứng lớp, kết quả đối chiếu và gợi ý hình. Thêm thứ mới vào SlideCanvas thì
    thêm cả ở đây.
    """
    slides: list[dict[str, Any]] = []
    for slide in video_slides(deck):
        entry: dict[str, Any] = {
            "text": [slide.title, slide.subtitle or "", slide.formula_latex or ""]
            + [slide.code_block or "", slide.code_language or "", slide.callout or ""],
            "lists": [slide.bullets, slide.left_column, slide.right_column],
            "layout": slide.layout,
            "bloom_level": slide.bloom_level,
            "image_key": slide.image_key,  # hình vẽ từ thông số: tên file là hash thông số
            "citations": slide.source_citations if options.slide.show_citations else [],
            "narration": slide.narration_script,
        }
        if rewritten := rewritten_spoken_sentences(
            slide.narration_script, language, pronunciations
        ):
            entry["spoken_narration"] = rewritten
        takes = sentence_takes(
            slide,
            voice=options.video.voice,
            language=language,
            speech_rate=options.video.speech_rate,
            pronunciations=pronunciations,
        )
        if any(takes):
            entry["voice_takes"] = takes
        if drawn := visible_elements(slide):
            entry["elements"] = [el.model_dump(mode="json") for el in drawn]
        if (pause := effective_pause_sec(slide)) != DEFAULT_PAUSE_SEC:
            entry["pause_after_sec"] = pause
        slides.append(entry)
    payload: dict[str, Any] = {
        "title": deck.deck_title,
        "framework": deck.pedagogical_framework,
        "theme": deck.theme.model_dump(),
        "slides": slides,
        "video": options.video.model_dump(),
        "language": language,
    }
    if deck.background_motif and deck.background_motif != "none":
        payload["background_motif"] = deck.background_motif
    return _digest(payload)


def narration_source_hash(slide: SlideSpec) -> str:
    """Dấu vết của những gì lời đọc nói tới; khác đi thì lời đọc cần xem lại (spec/11, 4.2)."""
    value: dict[str, Any] = {"text": visible_text(slide)}
    if slide.figure:
        value["figure"] = slide.figure.model_dump(mode="json")
    # Hai bố cục này lấy hình làm chính nên đổi hình cũng làm lời đọc cũ đi.
    if slide.layout in ("visual_focus", "image_split") and slide.image_key:
        value["image_key"] = slide.image_key
    return _digest(value)
