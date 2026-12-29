"""Hàm thuần xử lý văn bản cho danh sách cách đọc riêng của giáo viên."""

import re
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

_WHITESPACE_RE = re.compile(r"\s+")
_BOUNDARY_LEFT = r"(?<![\w₀-₉⁰-⁹])"
_BOUNDARY_RIGHT = r"(?![\w₀-₉⁰-⁹])"
_WORD_PART = r"(?:[^\W_]|[₀-₉⁰-⁹])+(?:[#+]+)?"
_TOKEN_RE = re.compile(
    rf"°[A-Za-z](?![\w₀-₉⁰-⁹])"
    rf"|{_WORD_PART}(?:/{_WORD_PART})+"
    rf"|{_WORD_PART}(?:\.{_WORD_PART})+"
    rf"|{_WORD_PART}"
)

_SUB_SUPER_DIGITS = frozenset("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹")
_TONE_MARKS = {
    "\u0300": 1,  # huyền
    "\u0301": 2,  # sắc
    "\u0309": 3,  # hỏi
    "\u0303": 4,  # ngã
    "\u0323": 5,  # nặng
}
_VOWEL_BASES = frozenset({"a", "ă", "â", "e", "ê", "i", "o", "ô", "ơ", "u", "ư", "y"})
_FRONT_VOWELS = frozenset({"e", "ê", "i", "y"})

_VALID_ONSETS = frozenset(
    {
        "",
        "b",
        "c",
        "ch",
        "d",
        "đ",
        "g",
        "gh",
        "gi",
        "h",
        "k",
        "kh",
        "l",
        "m",
        "n",
        "ng",
        "ngh",
        "nh",
        "p",
        "ph",
        "qu",
        "r",
        "s",
        "t",
        "th",
        "tr",
        "v",
        "x",
    }
)
_VALID_CODAS = frozenset({"", "c", "ch", "m", "n", "ng", "nh", "p", "t"})
_STOP_CODAS = frozenset({"c", "ch", "p", "t"})
_STOP_TONES = frozenset({2, 5})  # sắc, nặng

_OPEN_NUCLEI = frozenset(
    {
        "a",
        "e",
        "ê",
        "i",
        "o",
        "ô",
        "ơ",
        "u",
        "ư",
        "y",
        "ai",
        "ao",
        "au",
        "ay",
        "âu",
        "ây",
        "eo",
        "êu",
        "ia",
        "iu",
        "oa",
        "oe",
        "oi",
        "ôi",
        "ơi",
        "ua",
        "uê",
        "ui",
        "uơ",
        "uy",
        "ưa",
        "ưi",
        "ưu",
        "ya",
        "iêu",
        "oai",
        "oao",
        "oay",
        "oeo",
        "uây",
        "uôi",
        "uya",
        "uyu",
        "ươi",
        "ươu",
        "yêu",
    }
)

_MP_NUCLEI = frozenset(
    {
        "a",
        "ă",
        "â",
        "e",
        "ê",
        "i",
        "o",
        "ô",
        "ơ",
        "u",
        "ư",
        "iê",
        "yê",
        "uô",
        "ươ",
        "oa",
        "oă",
    }
)

_NT_NUCLEI = frozenset(
    {
        "a",
        "ă",
        "â",
        "e",
        "ê",
        "i",
        "o",
        "ô",
        "ơ",
        "u",
        "ư",
        "y",
        "iê",
        "yê",
        "uô",
        "ươ",
        "oa",
        "oă",
        "oe",
        "uâ",
        "uê",
        "uy",
        "uyê",
    }
)

_NGC_NUCLEI = frozenset(
    {
        "a",
        "ă",
        "â",
        "e",
        "o",
        "ô",
        "oo",
        "u",
        "ư",
        "iê",
        "yê",
        "uô",
        "ươ",
        "oa",
        "oă",
        "uâ",
    }
)

_NHCH_NUCLEI = frozenset({"a", "ê", "i", "y", "oa", "uê", "uy"})

_CODA_NUCLEI: dict[str, frozenset[str]] = {
    "": _OPEN_NUCLEI,
    "m": _MP_NUCLEI,
    "p": _MP_NUCLEI,
    "n": _NT_NUCLEI,
    "t": _NT_NUCLEI,
    "ng": _NGC_NUCLEI,
    "c": _NGC_NUCLEI,
    "nh": _NHCH_NUCLEI,
    "ch": _NHCH_NUCLEI,
}


@dataclass(frozen=True)
class PronunciationEntry:
    term: str
    reading: str | None


def normalize_term(value: str) -> str:
    """Chuẩn hóa NFC, gom khoảng trắng liên tiếp thành một dấu cách và cắt hai đầu."""
    nfc = unicodedata.normalize("NFC", value)
    return _WHITESPACE_RE.sub(" ", nfc).strip()


def normalize_reading(value: str | None) -> str | None:
    """Chuẩn hóa cách đọc; chuỗi rỗng hoặc toàn khoảng trắng trả None ("Đọc đúng rồi")."""
    if value is None:
        return None
    cleaned = normalize_term(value)
    return cleaned or None


def is_all_caps_term(term: str) -> bool:
    """Đúng khi có ít nhất một chữ cái và mọi chữ cái đều viết hoa."""
    letters = [ch for ch in term if ch.isalpha()]
    return bool(letters) and all(ch.isupper() for ch in letters)


def term_lookup_key(term: str) -> str:
    """Khóa tra cứu: mục viết hoa toàn bộ giữ nguyên chữ hoa, mục khác gộp casefold."""
    cleaned = normalize_term(term)
    return cleaned if is_all_caps_term(cleaned) else cleaned.casefold()


def _is_word_char(ch: str) -> bool:
    """Đúng khi ký tự là chữ cái, chữ số hoặc chỉ số trên/dưới."""
    return ch.isalnum() or ch in _SUB_SUPER_DIGITS


def _starts_with_symbol(term: str) -> bool:
    """Đúng khi mục bắt đầu bằng ký hiệu (không phải chữ, số, chỉ số trên/dưới)."""
    return bool(term) and not _is_word_char(term[0])


def _compile_terms_pattern(terms: Iterable[tuple[str, bool]]) -> re.Pattern[str] | None:
    """Tạo regex khớp trọn từ/cụm, ưu tiên cụm dài hơn rồi đến mục viết hoa toàn bộ."""
    ordered = sorted(terms, key=lambda item: (-len(item[0]), not item[1]))
    if not ordered:
        return None
    alternatives: list[str] = []
    for term, all_caps in ordered:
        core = r"\s+".join(re.escape(part) for part in term.split(" "))
        flag = "-i" if all_caps else "i"
        prefix = "" if _starts_with_symbol(term) else _BOUNDARY_LEFT
        alternatives.append(f"{prefix}(?{flag}:{core})")
    return re.compile(f"(?:{'|'.join(alternatives)}){_BOUNDARY_RIGHT}")


def _compile_rewriter(entries: Iterable[PronunciationEntry]) -> Callable[[str], str]:
    """Chuẩn bị bảng tra và regex một lần để tái sử dụng cho nhiều câu."""
    exact_map: dict[str, str | None] = {}
    ci_map: dict[str, str | None] = {}
    pattern_items: list[tuple[str, bool]] = []
    seen_keys: set[str] = set()

    for entry in entries:
        term = normalize_term(entry.term)
        if not term:
            continue
        key = term_lookup_key(term)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        reading = normalize_reading(entry.reading)
        all_caps = is_all_caps_term(term)
        pattern_items.append((term, all_caps))
        if all_caps:
            exact_map[term] = reading
        else:
            ci_map[term.casefold()] = reading

    pattern = _compile_terms_pattern(pattern_items)
    if pattern is None:
        return lambda text: unicodedata.normalize("NFC", text)

    def _replace(match: re.Match[str]) -> str:
        original = match.group(0)
        matched_norm = normalize_term(original)
        if matched_norm in exact_map:
            reading = exact_map[matched_norm]
        else:
            # Vài chữ hiếm như "İ" khớp regex nhưng casefold khác đi: giữ nguyên chữ gốc.
            reading = ci_map.get(matched_norm.casefold())
        if reading is None:
            return original
        start = match.start()
        if start > 0 and _is_word_char(match.string[start - 1]):
            return f" {reading}"
        return reading

    def _rewrite(text: str) -> str:
        normalized_text = unicodedata.normalize("NFC", text)
        if not normalized_text:
            return normalized_text
        return pattern.sub(_replace, normalized_text)

    return _rewrite


def contains_term(text: str, term: str) -> bool:
    """Đúng khi `text` có chứa `term` theo đúng quy tắc khớp từ của danh sách cách đọc."""
    cleaned = normalize_term(term)
    if not cleaned or not text:
        return False
    pattern = _compile_terms_pattern([(cleaned, is_all_caps_term(cleaned))])
    return pattern is not None and pattern.search(unicodedata.normalize("NFC", text)) is not None


def override_pronunciations(
    entries: Sequence[PronunciationEntry],
    override: PronunciationEntry,
) -> list[PronunciationEntry]:
    """Trả danh sách mới thay mục trùng `term_lookup_key` bằng `override`, không sửa danh sách cũ."""
    override_key = term_lookup_key(override.term)
    return [entry for entry in entries if term_lookup_key(entry.term) != override_key] + [override]


def make_pronunciation_rewriter(
    entries: Sequence[PronunciationEntry],
) -> Callable[[str], str] | None:
    """Trả hàm áp danh sách cách đọc (đã biên dịch sẵn regex), hoặc None nếu danh sách rỗng."""
    if not entries:
        return None
    return _compile_rewriter(entries)


def apply_pronunciations(text: str, entries: Iterable[PronunciationEntry]) -> str:
    """Thay chữ theo danh sách cách đọc trong một lượt duy nhất."""
    if not text:
        return ""
    return _compile_rewriter(entries)(text)


def serialize_pronunciations(
    entries: Iterable[PronunciationEntry],
) -> list[dict[str, str | None]]:
    """Chuyển danh sách cách đọc thành mảng JSON để chụp vào `job.run_input`."""
    return [{"term": entry.term, "reading": entry.reading} for entry in entries]


def deserialize_pronunciations(raw: Any) -> list[PronunciationEntry]:
    """Đọc lại bản chụp danh sách cách đọc từ `job.run_input`; thiếu hoặc sai kiểu thì trả rỗng."""
    if not isinstance(raw, list):
        return []
    result: list[PronunciationEntry] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        term = item.get("term")
        if not isinstance(term, str):
            continue
        reading = item.get("reading")
        result.append(
            PronunciationEntry(
                term=term,
                reading=reading if isinstance(reading, str) else None,
            )
        )
    return result


def _strip_vietnamese_tone(ch: str) -> tuple[str, int]:
    """Tách ký tự nguyên âm tiếng Việt thành (nguyên âm cơ sở, thanh điệu 0..5)."""
    nfd = unicodedata.normalize("NFD", ch)
    tone = 0
    kept: list[str] = []
    for part in nfd:
        if part in _TONE_MARKS:
            if tone != 0:
                return ("", -1)
            tone = _TONE_MARKS[part]
        else:
            kept.append(part)
    base = unicodedata.normalize("NFC", "".join(kept))
    return (base, tone)


def _is_valid_vietnamese_syllable(word: str) -> bool:
    """Kiểm tra một từ chỉ gồm chữ cái có phải âm tiết tiếng Việt hợp lệ hay không."""
    s = unicodedata.normalize("NFC", word).lower()
    if not s:
        return False

    # Tách dấu thanh và nhận diện nguyên âm / phụ âm.
    bases: list[str] = []
    is_vowel: list[bool] = []
    tone = 0
    for ch in s:
        if ch in {"f", "j", "w", "z"}:
            return False
        base, ch_tone = _strip_vietnamese_tone(ch)
        if ch_tone < 0:
            return False
        if ch_tone != 0:
            if tone != 0:
                return False
            tone = ch_tone
        if base in _VOWEL_BASES:
            bases.append(base)
            is_vowel.append(True)
        elif ch_tone == 0 and (ch == "đ" or ("a" <= ch <= "z")):
            bases.append(ch)
            is_vowel.append(False)
        else:
            return False

    first_vowel = next((i for i, v in enumerate(is_vowel) if v), -1)
    if first_vowel == -1:
        return False
    last_vowel = len(is_vowel) - 1 - next(i for i, v in enumerate(reversed(is_vowel)) if v)

    # Không được có phụ âm kẹt giữa hai nguyên âm.
    if not all(is_vowel[first_vowel : last_vowel + 1]):
        return False

    onset = "".join(bases[:first_vowel])
    nucleus = "".join(bases[first_vowel : last_vowel + 1])
    coda = "".join(bases[last_vowel + 1 :])

    # Xử lý âm đầu đặc biệt "qu" và "gi".
    if onset == "q":
        if not nucleus.startswith("u") or len(nucleus) < 2:
            return False
        onset = "qu"
        nucleus = nucleus[1:]
    elif onset == "g" and nucleus.startswith("i") and len(nucleus) >= 2:
        if nucleus.startswith("iê"):
            # "giếng", "giết", "giếc" dùng vần iê + phụ âm cuối.
            pass
        else:
            onset = "gi"
            nucleus = nucleus[1:]

    if onset not in _VALID_ONSETS or coda not in _VALID_CODAS:
        return False

    # Quy tắc chính tả c/k, g/gh, ng/ngh.
    first_nuc = nucleus[0]
    if onset in {"k", "gh", "ngh"} and first_nuc not in _FRONT_VOWELS:
        return False
    if onset in {"c", "ng"} and first_nuc in {"e", "ê", "i"}:
        return False
    if onset == "g" and first_nuc in {"e", "ê"}:
        return False

    # Âm tiết khép (c/ch/p/t) chỉ đi với thanh sắc hoặc nặng.
    if coda in _STOP_CODAS and tone not in _STOP_TONES:
        return False

    return nucleus in _CODA_NUCLEI[coda]


def _is_greek_letter(ch: str) -> bool:
    """Đúng khi ký tự là một chữ cái Hy Lạp."""
    return ch.isalpha() and unicodedata.name(ch, "").startswith("GREEK ")


def _is_slash_unit(parts: list[str]) -> bool:
    """Đúng khi cụm nối bằng '/' là đơn vị/cụm kỹ thuật nên giữ liền."""
    return (
        all(len(part) <= 3 for part in parts)
        and not any(_is_valid_vietnamese_syllable(part) for part in parts)
        and not all(len(part) >= 2 and is_all_caps_term(part) for part in parts)
    )


def _iter_candidate_tokens(text: str) -> Iterable[str]:
    """Tách văn bản thành các từ/cụm ứng viên, gộp đơn vị '/', cụm viết hoa '.' và '°X'."""
    for match in _TOKEN_RE.finditer(text):
        raw = match.group(0)
        if "/" in raw:
            parts = raw.split("/")
            if _is_slash_unit(parts):
                yield raw
            else:
                yield from parts
        elif "." in raw:
            parts = raw.split(".")
            caps_run: list[str] = []
            for part in parts:
                if is_all_caps_term(part):
                    caps_run.append(part)
                else:
                    if caps_run:
                        yield ".".join(caps_run)
                        caps_run.clear()
                    yield part
            if caps_run:
                yield ".".join(caps_run)
        else:
            yield raw


def _is_unusual_token(token: str) -> bool:
    """Nhận diện chữ viết tắt, công thức hoặc từ nước ngoài dễ đọc sai."""
    if len(token) == 1:
        return _is_greek_letter(token)
    if len(token) < 2 or not any(ch.isalpha() for ch in token):
        return False
    if "#" in token or "+" in token:
        return True
    if any(ch.isdigit() or ch in _SUB_SUPER_DIGITS for ch in token):
        return True
    if token.isupper():
        if token.isascii():
            return True
        return not _is_valid_vietnamese_syllable(token)
    if any(ch.isupper() for ch in token[1:]):
        return True
    return not _is_valid_vietnamese_syllable(token)


def find_unusual_terms(
    text: str,
    known: Iterable[PronunciationEntry | str] = (),
) -> list[str]:
    """Tìm từ viết tắt và từ nước ngoài chưa có trong danh sách đã biết."""
    normalized_text = unicodedata.normalize("NFC", text)
    if not normalized_text:
        return []

    known_items: list[tuple[str, bool]] = []
    seen_known: set[str] = set()
    for item in known:
        raw_term = item.term if isinstance(item, PronunciationEntry) else str(item)
        term = normalize_term(raw_term)
        if not term:
            continue
        key = term_lookup_key(term)
        if key in seen_known:
            continue
        seen_known.add(key)
        known_items.append((term, is_all_caps_term(term)))

    masked = normalized_text
    known_pattern = _compile_terms_pattern(known_items)
    if known_pattern is not None:
        masked = known_pattern.sub(lambda m: " " * (m.end() - m.start()), normalized_text)

    results: list[str] = []
    seen_found: set[str] = set()
    for token in _iter_candidate_tokens(masked):
        if not _is_unusual_token(token):
            continue
        key = term_lookup_key(token)
        if key in seen_found:
            continue
        seen_found.add(key)
        results.append(token)
    return results
