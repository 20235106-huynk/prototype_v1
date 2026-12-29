"""Phần tài liệu của một bài, và dấu vết nguồn để biết dàn ý hay slide đã cũ."""

import hashlib
import json
import unicodedata
from collections.abc import Sequence
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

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
    return _digest(
        {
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
    )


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
