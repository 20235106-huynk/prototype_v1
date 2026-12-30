"""Tách lời đọc thành từng câu để gửi TTS và ghép mốc thời gian làm phụ đề."""

import logging
import math
import re
from collections.abc import Callable
from typing import Any

from app.media.slide_spec import Caption
from app.media.tts_normalizer import normalize_for_tts

logger = logging.getLogger(__name__)

# VieNeu dễ đọc sai câu quá ngắn nên ghép với câu liền kề.
MIN_SENTENCE_CHARS = 30

_SENTENCE_MARKS = ".!?…。"
# Dấu cuối cùng của cụm dấu kết thúc câu, theo sau là khoảng trắng.
_SENTENCE_BREAK = re.compile(rf"([{_SENTENCE_MARKS}])\s+")

# Chữ viết tắt phổ biến không phải chỗ kết thúc câu.
_ABBREVIATIONS = frozenset(
    {
        "tp",
        "gs",
        "pgs",
        "ts",
        "ths",
        "ks",
        "bs",
        "cn",
        "gv",
        "hs",
        "sv",
        "tt",
        "đh",
        "mr",
        "mrs",
        "ms",
        "dr",
        "prof",
        "vs",
        "fig",
        "e.g",
        "i.e",
    }
)


def _split_line(line: str) -> list[str]:
    parts: list[str] = []
    start = 0
    for match in _SENTENCE_BREAK.finditer(line):
        before = line[start : match.start()]
        # Chỉ dấu chấm đứng một mình mới có thể thuộc chữ viết tắt; "..." hay "?." thì không.
        if match.group(1) == "." and not before.endswith(tuple(_SENTENCE_MARKS)):
            stripped = before.strip()
            if stripped:
                last_token = stripped.rsplit(None, 1)[-1]
                clean_token = last_token.lstrip("(\"'`*_-")
                if clean_token.lower() in _ABBREVIATIONS:
                    continue
                if clean_token.isdigit() and stripped == last_token:
                    continue
        piece = line[start : match.end(1)].strip()
        if piece:
            parts.append(piece)
        start = match.end()
    tail = line[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _merge_short(sentences: list[str], min_chars: int = MIN_SENTENCE_CHARS) -> list[str]:
    merged: list[str] = []
    pending = ""
    for sentence in sentences:
        current = f"{pending} {sentence}" if pending else sentence
        if len(current) < min_chars:
            pending = current
        else:
            merged.append(current)
            pending = ""
    if pending:
        if merged:
            merged[-1] = f"{merged[-1]} {pending}"
        else:
            merged.append(pending)
    return merged


def split_sentences(script: str) -> list[str]:
    """Tách lời đọc thành các câu đủ dài để TTS đọc tự nhiên, không mất từ nào."""
    raw_sentences: list[str] = []
    for line in script.splitlines():
        stripped = line.strip()
        if stripped:
            raw_sentences.extend(_split_line(stripped))
    if not raw_sentences:
        return []
    return _merge_short(raw_sentences)


def sentences_for_tts(
    script: str,
    language: str = "vi",
    *,
    rewrite: Callable[[str], str] | None = None,
) -> list[tuple[str, str]]:
    """Trả về cặp (câu gốc, câu đã chuẩn hóa). Tách câu làm đổi kết quả chuẩn hóa thì giữ cả đoạn."""
    whole_spoken = normalize_for_tts(script, language)
    if not whole_spoken:
        return []
    pairs: list[tuple[str, str]] = []
    for raw in split_sentences(script):
        spoken = normalize_for_tts(raw, language)
        if spoken:
            pairs.append((raw, spoken))
    if not pairs:
        return []
    joined_spoken = " ".join(spoken for _, spoken in pairs)
    if joined_spoken.split() != whole_spoken.split():
        pairs = [(script.strip(), whole_spoken)]
    if rewrite is not None:
        return [(raw, rewrite(spoken)) for raw, spoken in pairs]
    return pairs


def _is_valid_time(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def pair_captions(sentences: list[str], segments: Any) -> list[Caption] | None:
    """Ghép câu gốc với mốc thời gian từ TTS. Mốc sai định dạng hoặc lùi thời gian thì trả None."""
    if not isinstance(segments, list):
        logger.warning("Ignoring TTS segments: expected list, got %s", type(segments).__name__)
        return None
    if len(segments) != len(sentences):
        logger.warning(
            "Ignoring TTS segments: count %d does not match %d sentences",
            len(segments),
            len(sentences),
        )
        return None
    captions: list[Caption] = []
    prev_end = 0.0
    for sentence, segment in zip(sentences, segments, strict=True):
        if not isinstance(segment, dict):
            logger.warning("Ignoring TTS segments: segment is not a dict")
            return None
        start, end = segment.get("start"), segment.get("end")
        if not (_is_valid_time(start) and _is_valid_time(end)):
            logger.warning("Ignoring TTS segments: non-numeric or non-finite timestamps")
            return None
        start_f, end_f = float(start), float(end)
        if start_f < 0 or end_f < start_f or start_f < prev_end:
            logger.warning(
                "Ignoring TTS segments: invalid timestamps start=%s end=%s prev_end=%s",
                start_f,
                end_f,
                prev_end,
            )
            return None
        prev_end = end_f
        if end_f > start_f:
            captions.append(Caption(text=sentence, start=start_f, end=end_f))
    return captions or None
