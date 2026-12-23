"""Test chọn trang PDF nào phải gửi OCR, trên PDF tạo ngay trong test."""

import fitz
import pytest

from app.core.config import settings
from app.domains.materials.parser import DocumentProcessor, ProcessedMaterial
from tests.sample_files import make_image

# Font dựng sẵn của PyMuPDF có đủ tiếng Việt và ký hiệu toán.
FONT = fitz.Font("cjk").buffer
ENGLISH = "The net force on a body equals its mass multiplied by its acceleration. "
VIETNAMESE = "Định luật II Newton: gia tốc của vật tỉ lệ thuận với lực tác dụng lên nó. "
MATH = "Với mọi x ∈ ℝ: ∑ aᵢ ≤ √(n·∑ aᵢ²), ∫ f(x) dx ≥ 0, α + β ≠ π, Δ → ∞. "
REPLACEMENT = "\N{REPLACEMENT CHARACTER}"
PRIVATE_USE = chr(0xE000)
LEFT = fitz.Rect(50, 100, 291, 780)
RIGHT = fitz.Rect(303, 100, 545, 780)
FULL = fitz.Rect(50, 100, 545, 780)


class FakeOCR:
    def __init__(self, reply: str = "Chữ từ OCR.", error: Exception | None = None) -> None:
        self.reply, self.error = reply, error
        self.calls: list[str] = []

    async def extract_markdown_from_image(self, *, page_label: str, **_: object) -> str:
        self.calls.append(page_label)
        if self.error:
            raise self.error
        return self.reply


def _write(page: fitz.Page, rect: fitz.Rect, text: str, align: int = fitz.TEXT_ALIGN_LEFT) -> None:
    page.insert_font(fontname="F0", fontbuffer=FONT)
    left_over = page.insert_textbox(rect, text, fontname="F0", fontsize=10, align=align)
    assert left_over >= 0, "chữ không vừa khung"


def one_column(page: fitz.Page, sentence: str = ENGLISH) -> None:
    _write(page, FULL, sentence * 25)


def two_columns(page: fitz.Page, sentence: str = ENGLISH) -> None:
    for rect in (LEFT, RIGHT):
        _write(page, rect, sentence * 18, fitz.TEXT_ALIGN_JUSTIFY)


def two_columns_with_title(page: fitz.Page) -> None:
    title = fitz.Rect(150, 50, 445, 90)
    _write(page, title, "A centred title of the paper", fitz.TEXT_ALIGN_CENTER)
    two_columns(page)


def table_with_long_cells(page: fitz.Page) -> None:
    _write(page, fitz.Rect(50, 40, 545, 90), ENGLISH * 2)
    for row in range(4):
        for left, right in ((50, 297), (297, 545)):
            cell = fitz.Rect(left, 100 + row * 110, right, 210 + row * 110)
            page.draw_rect(cell)
            _write(page, cell + (6, 6, -6, -6), ENGLISH * 3)


def figure_beside_text(page: fitz.Page) -> None:
    _write(page, LEFT, ENGLISH * 18)
    page.insert_image(fitz.Rect(310, 120, 545, 320), stream=make_image((235, 200), "blue"))
    _write(page, fitz.Rect(310, 330, 545, 370), "Figure 1. A block on a plane.")


def two_short_lists(page: fitz.Page) -> None:
    _write(page, fitz.Rect(50, 50, 545, 90), ENGLISH)
    _write(page, LEFT, "\n".join(f"- item {n}" for n in range(20)))
    _write(page, RIGHT, "\n".join(f"- mục {n}" for n in range(20)))


def centred_heading(page: fitz.Page) -> None:
    heading = fitz.Rect(150, 50, 445, 90)
    _write(page, heading, "Chapter 2: Newton's laws", fitz.TEXT_ALIGN_CENTER)
    one_column(page)


def few_broken_characters(page: fitz.Page) -> None:
    _write(page, FULL, ENGLISH * 10 + f"{REPLACEMENT} {REPLACEMENT} {PRIVATE_USE} {PRIVATE_USE}")


def broken_font(page: fitz.Page) -> None:
    _write(page, FULL, (ENGLISH + REPLACEMENT * 6 + " ") * 8)


def private_use_glyphs(page: fitz.Page) -> None:
    _write(page, FULL, (ENGLISH + PRIVATE_USE * 6 + " ") * 8)


def scan(page: fitz.Page) -> None:
    pass


def make_pages(*draws) -> bytes:
    with fitz.open() as doc:
        for draw in draws:
            draw(doc.new_page())
        return doc.tobytes()


async def read(ocr: FakeOCR, *draws) -> ProcessedMaterial:
    return await DocumentProcessor(ocr).process(filename="bai.pdf", content=make_pages(*draws))


@pytest.mark.parametrize(
    "draw",
    [
        one_column,
        lambda page: one_column(page, VIETNAMESE),
        lambda page: one_column(page, MATH),
        table_with_long_cells,
        figure_beside_text,
        two_short_lists,
        centred_heading,
        few_broken_characters,
    ],
    ids=[
        "one_column",
        "vietnamese",
        "math",
        "table",
        "figure",
        "short_lists",
        "centred_heading",
        "few_broken_characters",
    ],
)
async def test_readable_page_does_not_call_ocr(draw):
    ocr = FakeOCR()
    result = await read(ocr, draw)

    assert ocr.calls == []
    assert result.ocr_used is False


@pytest.mark.parametrize(
    "draw",
    [
        two_columns,
        lambda page: two_columns(page, VIETNAMESE),
        two_columns_with_title,
        broken_font,
        private_use_glyphs,
    ],
    ids=["two_columns", "vietnamese_columns", "columns_with_title", "replacement", "private_use"],
)
async def test_complex_page_is_replaced_by_ocr(draw):
    ocr = FakeOCR()
    result = await read(ocr, draw)

    assert ocr.calls == ["Page 1"]
    assert result.ocr_used is True
    assert result.text == "Chữ từ OCR."


async def test_sample_text_survives_the_pdf():
    """Nếu font làm mất dấu hay ký hiệu thì các ca không gọi OCR ở trên không còn nghĩa."""
    result = await read(
        FakeOCR(),
        lambda page: one_column(page, VIETNAMESE),
        lambda page: one_column(page, MATH),
    )

    assert "Định luật II Newton" in result.text
    assert "∑" in result.text and "ℝ" in result.text


async def test_scans_take_the_ocr_budget_before_complex_pages(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "OCR_MAX_PAGES", 2)
    ocr = FakeOCR()
    # Đọc khoảng dài hơn giới hạn để thấy trần tính trên cả lần đọc.
    result = await DocumentProcessor(ocr).process(
        filename="bai.pdf",
        content=make_pages(two_columns, two_columns, scan),
        page_range=(1, 3),
    )

    assert ocr.calls == ["Page 1", "Page 3"]
    assert "## Page 2" in result.text and "net force" in result.text


async def test_ocr_error_keeps_the_pdf_text_and_stops_optional_calls():
    ocr = FakeOCR(error=RuntimeError("OCR sập"))
    result = await read(ocr, two_columns, two_columns)

    assert ocr.calls == ["Page 1"]
    assert result.ocr_used is False
    assert {s["page_start"] for s in result.sections if "net force" in s["content"]} == {1, 2}


async def test_empty_ocr_answer_keeps_the_pdf_text():
    result = await read(FakeOCR(reply="  "), two_columns)

    assert result.ocr_used is False
    assert "net force" in result.text


async def test_ocr_error_on_a_scanned_page_still_fails():
    """Trang scan không có gì để giữ; báo lỗi để giáo viên thử lại."""
    with pytest.raises(RuntimeError):
        await read(FakeOCR(error=RuntimeError("OCR sập")), one_column, scan)
