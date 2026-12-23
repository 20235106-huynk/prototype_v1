"""Dọn lời đọc trước khi đưa sang TTS.

Bộ đọc (sea-g2p trong VieNeu) tự đọc được %, ≥, m², công thức. Ở đây chỉ sửa phần nó đọc sai;
cách đọc phụ thuộc ngữ cảnh (→ là "suy ra" hay "tạo thành") do LLM viết sẵn trong lời đọc.
"""

import re

# Chỉ xóa dấu đi theo cặp và ôm sát chữ, để không đụng tới 2**3, snake_case.
_PAIRED_MARKS = [
    re.compile(r"(?<![\w*])\*\*(?=\S)(.+?)(?<=\S)\*\*(?![\w*])"),
    re.compile(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)"),
    re.compile(r"`([^`\n]+)`"),
]
# Dấu # đầu dòng phải có dấu cách theo sau, để giữ C#.
_HEADING = re.compile(r"^[ \t]{0,3}#{1,6}[ \t]+", re.MULTILINE)

# Số liền trước != là giai thừa: 5!=120. Lookaround để bỏ qua toán tử dài hơn như ===, !==.
_TYPED_OPERATORS = [
    (re.compile(r"(?<![<>=!])<=>(?![=>])"), "⇔"),
    (re.compile(r"(?<![<>=!])=>(?![=>])"), "⇒"),
    (re.compile(r"(?<![<>=!])>=(?![=>])"), "≥"),
    (re.compile(r"(?<![<>=!])<=(?![=>])"), "≤"),
    (re.compile(r"(?<![\d<>=!])!=(?![=>])"), "≠"),
]


def normalize_for_tts(text: str, language: str = "vi") -> str:
    """Trả về câu đã sẵn sàng để đọc."""
    text = _HEADING.sub("", text)
    for mark in _PAIRED_MARKS:
        text = mark.sub(r"\1", text)
    if language == "vi":
        for typed, symbol in _TYPED_OPERATORS:
            text = typed.sub(symbol, text)
    return text.strip()
