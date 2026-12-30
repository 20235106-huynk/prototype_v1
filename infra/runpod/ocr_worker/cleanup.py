"""Dọn Markdown của PaddleOCR-VL cho gọn, chỉ giữ chữ, công thức và bảng."""

import re
from html.parser import HTMLParser

# Hình đã cắt ra nằm ở máy GPU, liên kết tới nó vô nghĩa với ứng dụng.
_IMAGE = re.compile(r"<img\b[^>]*>")
_WRAPPER = re.compile(r"</?(?:div|html|body)\b[^>]*>")
_TABLE = re.compile(r"<table\b.*?</table>", re.DOTALL)
# Model viết "$ x^2 $"; bộ vẽ công thức của ứng dụng cần "$x^2$".
_INLINE_MATH = re.compile(r"(?<!\$)\$[ \t]+([^$\n]+?)[ \t]+\$(?!\$)")


class _TableReader(HTMLParser):
    """Đọc các ô của bảng. Ô gộp chỉ ghi chữ ở ô đầu, các ô còn lại để trống."""

    def __init__(self) -> None:
        super().__init__()
        self.cells: dict[tuple[int, int], str] = {}
        self.row = -1
        self._position: tuple[int, int] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self.row += 1
        elif tag in {"td", "th"}:
            self.row = max(self.row, 0)
            column = 0
            while (self.row, column) in self.cells:
                column += 1
            spans = dict(attrs)
            for down in range(self._span(spans.get("rowspan"))):
                for right in range(self._span(spans.get("colspan"))):
                    self.cells[self.row + down, column + right] = ""
            self._position = (self.row, column)
        elif tag == "br" and self._position:
            self.cells[self._position] += " "

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"}:
            self._position = None

    def handle_data(self, data: str) -> None:
        if self._position:
            self.cells[self._position] += data

    @staticmethod
    def _span(value: str | None) -> int:
        # Chặn số vô lý do model đọc nhầm.
        return min(max(int(value), 1), 50) if value and value.isdecimal() else 1


def _to_pipe_table(match: re.Match[str]) -> str:
    """Bảng HTML thành bảng Markdown, dạng mà các bước đọc sau của ứng dụng hiểu được."""
    reader = _TableReader()
    reader.feed(match[0])
    if not reader.cells:
        return ""
    width = max(column for _, column in reader.cells) + 1
    lines = []
    for row in range(reader.row + 1):
        texts = (reader.cells.get((row, column), "") for column in range(width))
        cells = (" ".join(text.split()).replace("|", "\\|") for text in texts)
        lines.append(f"| {' | '.join(cells)} |")
    lines.insert(1, "|" + " --- |" * width)
    return "\n\n" + "\n".join(lines) + "\n\n"


def clean_markdown(text: str) -> str:
    text = _IMAGE.sub("", text)
    text = _TABLE.sub(_to_pipe_table, text)
    text = _WRAPPER.sub("", text)
    text = _INLINE_MATH.sub(r"$\1$", text)
    lines = [line.rstrip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
