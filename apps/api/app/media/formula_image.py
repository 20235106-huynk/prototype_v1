"""Vẽ công thức LaTeX thành PNG nền trong bằng mathtext của matplotlib (không cần cài TeX)."""

import io
import re
import threading

from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties, findfont, get_font
from matplotlib.mathtext import MathTextParser

FONT_SIZE = 32
DPI = 300
MAX_LENGTH = 500

# Lệnh LaTeX hay gặp mà mathtext không biết tên, đổi sang tên tương đương.
_ALIASES = {
    "le": r"\leq",
    "ge": r"\geq",
    "ne": r"\neq",
    "tfrac": r"\frac",
    "implies": r"\Rightarrow",
    "iff": r"\Leftrightarrow",
    "displaystyle": "",
}
_ALIAS_PATTERN = re.compile(r"\\(" + "|".join(_ALIASES) + r")(?![A-Za-z])")

# Bộ phân tích của mathtext dùng chung trạng thái, không an toàn khi gọi từ nhiều luồng.
_lock = threading.Lock()


def _strip_delimiters(latex: str) -> str:
    text = " ".join(latex.split())
    for start, end in (("$$", "$$"), (r"\[", r"\]"), (r"\(", r"\)"), ("$", "$")):
        if text.startswith(start) and text.endswith(end) and len(text) > len(start + end):
            return text[len(start) : -len(end)].strip()
    return text


def render_formula(latex: str, color: str) -> bytes | None:
    """Trả PNG của công thức, hoặc None nếu mathtext không vẽ đúng được."""
    if len(latex) > MAX_LENGTH:
        return None
    body = _ALIAS_PATTERN.sub(lambda m: _ALIASES[m.group(1)], _strip_delimiters(latex))
    if not body:
        return None
    text = f"${body}$"
    prop = FontProperties(family="DejaVu Sans", size=FONT_SIZE)
    try:
        with _lock:
            # Ký tự thiếu trong font bị thay bằng hình giả mà không báo lỗi.
            charmap = get_font(findfont(prop)).get_charmap()
            if any(ord(char) > 127 and ord(char) not in charmap for char in body):
                return None
            size = MathTextParser("path").parse(text, dpi=72, prop=prop)
            width, height = size.width + 4, size.height + 4
            figure = Figure(figsize=(width / 72, height / 72))
            figure.text(
                2 / width, (size.depth + 2) / height, text, fontproperties=prop, color=color
            )
            buffer = io.BytesIO()
            figure.savefig(buffer, format="png", dpi=DPI, transparent=True)
    except Exception:  # LaTeX do AI hoặc giáo viên gõ có thể gây đủ loại lỗi.
        return None
    return buffer.getvalue()
