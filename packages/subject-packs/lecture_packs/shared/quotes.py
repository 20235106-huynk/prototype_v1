"""Đối chiếu trích dẫn nguyên văn với tài liệu nguồn, dùng chung cho nhiều gói môn."""

from __future__ import annotations

import re
import unicodedata
from bisect import bisect_right
from dataclasses import dataclass
from typing import Literal

QuoteStatus = Literal["exact", "joined_lines", "mismatch"]

MAX_SHORT_LINE_LETTERS = 60

# Bỏ dấu Markdown phổ biến nhưng giữ nguyên chữ bên trong.
_MD_LINK_RE = re.compile(r"\[([^\]\n]+)\]\([^)\n]+\)")
_MD_LINE_PREFIX_RE = re.compile(r"^\s*(?:#{1,6}\s+|>\s?)")
_MD_EDGE_UNDERSCORE_RE = re.compile(r"(?<!\w)_+|_+(?!\w)")
_MD_SYMBOLS_RE = re.compile(r"\*+|~~|`+")

# Đưa dấu ngoặc và gạch ngang về một kiểu duy nhất.
_CHAR_TRANS = str.maketrans(
    {
        "“": '"',
        "”": '"',
        "„": '"',
        "«": '"',
        "»": '"',
        "‘": "'",
        "’": "'",
        "–": "-",
        "—": "-",
        "−": "-",
        "‐": "-",
        "‑": "-",
        "‒": "-",
        "\u00a0": " ",
    }
)

# Chuẩn hóa dấu thanh kiểu cũ (hòa, khỏe, thủy) và kiểu mới (hoà, khoẻ, thuỷ) về cùng một dạng.
_OLD_TO_NEW_TONE: dict[str, str] = {
    "óa": "oá",
    "òa": "oà",
    "ỏa": "oả",
    "õa": "oã",
    "ọa": "oạ",
    "óe": "oé",
    "òe": "oè",
    "ỏe": "oẻ",
    "õe": "oẽ",
    "ọe": "oẹ",
    "úy": "uý",
    "ùy": "uỳ",
    "ủy": "uỷ",
    "ũy": "uỹ",
    "ụy": "uỵ",
}
_TONE_RE = re.compile("|".join(_OLD_TO_NEW_TONE))

_WHITESPACE_RE = re.compile(r"\s+")

# Dấu lược, dấu xuống dòng hoặc dấu `/` ngăn hai dòng: mỗi dòng được so riêng.
_SEGMENT_SPLIT_RE = re.compile(
    r"\[\s*(?:\.\.\.+|…+)\s*\]"
    r"|\(\s*(?:\.\.\.+|…+)\s*\)"
    r"|…+"
    r"|\.{3,}"
    r"|\s+/\s*"
    r"|\s*/\s+"
    r"|\s*\n\s*"
)


def _strip_markdown_line(line: str) -> str:
    cleaned = _MD_LINE_PREFIX_RE.sub("", line)
    cleaned = _MD_LINK_RE.sub(r"\1", cleaned)
    cleaned = _MD_SYMBOLS_RE.sub("", cleaned)
    cleaned = _MD_EDGE_UNDERSCORE_RE.sub("", cleaned)
    return cleaned.strip()


def _strip_edge_punctuation(text: str) -> str:
    start = 0
    end = len(text)
    while start < end and not text[start].isalnum():
        start += 1
    while end > start and not text[end - 1].isalnum():
        end -= 1
    return text[start:end]


def _normalize_tone(text: str) -> str:
    return _TONE_RE.sub(lambda m: _OLD_TO_NEW_TONE[m.group(0)], text)


def normalize_text(text: str) -> str:
    """Chuẩn hóa chuỗi để so sánh nguyên văn: bỏ khác biệt vô hại, giữ nguyên từ và thứ tự."""
    nfc = unicodedata.normalize("NFC", text)
    lines = [_strip_markdown_line(line) for line in nfc.splitlines()]
    joined = " ".join(line for line in lines if line)
    folded = joined.translate(_CHAR_TRANS).casefold()
    toned = _normalize_tone(folded)
    collapsed = _WHITESPACE_RE.sub(" ", toned).strip()
    return _strip_edge_punctuation(collapsed)


def _normalize_line_body(cleaned_line: str) -> str:
    folded = cleaned_line.translate(_CHAR_TRANS).casefold()
    toned = _normalize_tone(folded)
    return _WHITESPACE_RE.sub(" ", toned).strip()


def _starts_with_upper(cleaned_line: str) -> bool:
    for ch in cleaned_line:
        if ch.isalpha():
            return ch.isupper()
        if ch.isdigit():
            return False
    return False


def _has_word_boundaries(haystack: str, start: int, end: int) -> bool:
    if start > 0 and haystack[start].isalnum() and haystack[start - 1].isalnum():
        return False
    if end < len(haystack) and haystack[end - 1].isalnum() and haystack[end].isalnum():
        return False
    return True


@dataclass(frozen=True)
class _LineMeta:
    letter_count: int
    starts_upper: bool


@dataclass(frozen=True)
class QuoteCheckResult:
    """Kết quả đối chiếu một câu hoặc một đoạn trích với tài liệu nguồn."""

    status: QuoteStatus
    segment: str = ""


class SourceIndex:
    """Chỉ mục chuẩn hóa của tài liệu nguồn để kiểm tra nhiều đoạn trích nhanh."""

    def __init__(
        self,
        norm_text: str,
        line_starts: tuple[int, ...],
        line_meta: tuple[_LineMeta, ...],
    ) -> None:
        self._norm_text = norm_text
        self._line_starts = line_starts
        self._line_meta = line_meta

    @classmethod
    def from_text(cls, text: str) -> SourceIndex:
        nfc = unicodedata.normalize("NFC", text)
        norm_parts: list[str] = []
        line_starts: list[int] = []
        line_meta: list[_LineMeta] = []
        cursor = 0

        for raw_line in nfc.splitlines():
            cleaned = _strip_markdown_line(raw_line)
            if not cleaned:
                continue
            norm_line = _normalize_line_body(cleaned)
            if not norm_line:
                continue
            if norm_parts:
                cursor += 1  # khoảng trắng nối giữa hai dòng
            line_starts.append(cursor)
            line_meta.append(
                _LineMeta(
                    letter_count=sum(1 for ch in cleaned if ch.isalpha()),
                    starts_upper=_starts_with_upper(cleaned),
                )
            )
            norm_parts.append(norm_line)
            cursor += len(norm_line)

        return cls(" ".join(norm_parts), tuple(line_starts), tuple(line_meta))

    @property
    def is_empty(self) -> bool:
        return not self._norm_text

    def _find_match(self, needle: str, start_pos: int) -> int:
        """Tìm vị trí xuất hiện đầu tiên của `needle` từ `start_pos`, tôn trọng ranh giới từ."""
        haystack = self._norm_text
        pos = haystack.find(needle, start_pos)
        while pos != -1:
            if _has_word_boundaries(haystack, pos, pos + len(needle)):
                return pos
            pos = haystack.find(needle, pos + 1)
        return -1

    def _crosses_short_capitalized_break(self, start: int, end: int) -> bool:
        """Đoạn khớp vắt qua dấu xuống dòng giữa hai dòng ngắn mà dòng sau mở đầu chữ hoa."""
        if not self._line_starts or end <= start:
            return False
        first_line = bisect_right(self._line_starts, start) - 1
        last_line = bisect_right(self._line_starts, end - 1) - 1
        if first_line < 0 or last_line <= first_line:
            return False
        for idx in range(first_line, last_line):
            prev_line = self._line_meta[idx]
            next_line = self._line_meta[idx + 1]
            if (
                prev_line.letter_count <= MAX_SHORT_LINE_LETTERS
                and next_line.letter_count <= MAX_SHORT_LINE_LETTERS
                and next_line.starts_upper
            ):
                return True
        return False

    def contains_phrase(self, phrase: str) -> bool:
        """Kiểm tra cụm từ có xuất hiện trong tài liệu nguồn hay không."""
        needle = normalize_text(phrase)
        if not needle:
            return True
        return self._find_match(needle, 0) != -1

    def check_quote(self, quote: str) -> QuoteCheckResult:
        """So một câu trích dẫn với tài liệu nguồn.

        Tách theo dấu lược, dấu xuống dòng và dấu `/` ngăn dòng; từng đoạn phải xuất hiện đúng thứ tự.
        Nếu một đoạn khớp nhưng vắt qua ngắt dòng của hai dòng ngắn mở đầu chữ hoa thì báo riêng.
        """
        if self.is_empty:
            return QuoteCheckResult("exact")

        raw_segments = _SEGMENT_SPLIT_RE.split(quote)
        cursor = 0
        joined_segment: str | None = None

        for raw_seg in raw_segments:
            needle = normalize_text(raw_seg)
            if not needle:
                continue
            pos = self._find_match(needle, cursor)
            if pos == -1:
                return QuoteCheckResult("mismatch", raw_seg.strip() or quote.strip())

            # Nếu đoạn khớp vắt qua ngắt dòng đáng ngờ, tìm thử xem có chỗ khớp sạch nào không.
            # Luôn giữ `pos` sớm nhất cho `cursor` để không làm lệch thứ tự các đoạn tiếp theo.
            if self._crosses_short_capitalized_break(pos, pos + len(needle)):
                alt = self._find_match(needle, pos + 1)
                has_clean = False
                while alt != -1:
                    if not self._crosses_short_capitalized_break(alt, alt + len(needle)):
                        has_clean = True
                        break
                    alt = self._find_match(needle, alt + 1)
                if not has_clean and joined_segment is None:
                    joined_segment = raw_seg.strip() or quote.strip()

            cursor = pos + len(needle)

        if joined_segment is not None:
            return QuoteCheckResult("joined_lines", joined_segment)
        return QuoteCheckResult("exact")


def check_quote(quote: str, source: str) -> QuoteCheckResult:
    """Hàm tiện ích so một đoạn trích với chuỗi tài liệu."""
    return SourceIndex.from_text(source).check_quote(quote)


def phrase_in_text(phrase: str, text: str) -> bool:
    """Kiểm tra cụm từ có mặt trong đoạn văn bản sau khi chuẩn hóa."""
    return SourceIndex.from_text(text).contains_phrase(phrase)
