"""Test chọn trang PDF nào phải gửi OCR, trên PDF tạo ngay trong test."""

import fitz
import pytest

from app.core.config import settings
from app.domains.materials.parser import DocumentProcessor, ProcessedMaterial
from tests.sample_files import make_image

ENGLISH = "The net force on a body equals its mass multiplied by its acceleration. "
VIETNAMESE = "Định luật II Newton: gia tốc của vật tỉ lệ thuận với lực tác dụng lên nó. "
REPLACEMENT, PRIVATE_USE = 0xFFFD, 0xE000
MATH = "Với mọi x ∈ ℝ: ∑ aᵢ ≤ √(n·∑ aᵢ²), ∫ f(x) dx ≥ 0, α + β ≠ π, Δ → ∞. "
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


def _write(page: fitz.Page, rect: fitz.Rect, text: str, align: str = "left") -> None:
    """Vẽ bằng HTML vì PyMuPDF tự chọn font đủ tiếng Việt và ký hiệu toán."""
    html = f'<p style="font-size: 10px; text-align: {align}">{text}</p>'
    spare_height, _ = page.insert_htmlbox(rect, html, scale_low=1)
    assert spare_height >= 0, "chữ không vừa khung"


def _write_broken(page: fitz.Page, text: str, codepoint: int) -> None:
    """Chữ có bảng mã font hỏng: mọi dấu # trong text đọc ra thành ký tự `codepoint`."""
    assert page.insert_textbox(FULL, text, fontname="helv", fontsize=10) >= 0
    # MuPDF bỏ qua ánh xạ thẳng tới U+FFFD; nửa cặp surrogate lẻ thì nó đọc ra U+FFFD.
    target = 0xD800 if codepoint == REPLACEMENT else codepoint
    cmap = (
        "/CIDInit /ProcSet findresource begin 12 dict begin begincmap "
        "1 begincodespacerange <00> <FF> endcodespacerange "
        "2 beginbfrange <20> <22> <0020> <24> <7E> <0024> endbfrange "
        f"1 beginbfchar <23> <{target:04X}> endbfchar "
        "endcmap end end"
    )
    doc = page.parent
    xref = doc.get_new_xref()
    doc.update_object(xref, "<<>>")
    doc.update_stream(xref, cmap.encode())
    [font] = page.get_fonts()
    doc.xref_set_key(font[0], "ToUnicode", f"{xref} 0 R")


def one_column(page: fitz.Page, sentence: str = ENGLISH) -> None:
    _write(page, FULL, sentence * 25)


def two_columns(page: fitz.Page, sentence: str = ENGLISH) -> None:
    for rect in (LEFT, RIGHT):
        _write(page, rect, sentence * 18, "justify")


def two_columns_with_title(page: fitz.Page) -> None:
    title = fitz.Rect(150, 50, 445, 90)
    _write(page, title, "A centred title of the paper", "center")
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
    _write(page, LEFT, "<br>".join(f"- item {n}" for n in range(20)))
    _write(page, RIGHT, "<br>".join(f"- mục {n}" for n in range(20)))


def centred_heading(page: fitz.Page) -> None:
    heading = fitz.Rect(150, 50, 445, 90)
    _write(page, heading, "Chapter 2: Newton's laws", "center")
    one_column(page)


def few_broken_characters(page: fitz.Page) -> None:
    _write_broken(page, ENGLISH * 10 + "# # # #", REPLACEMENT)


def replacement_characters(page: fitz.Page) -> None:
    _write_broken(page, (ENGLISH + "###### ") * 8, REPLACEMENT)


def private_use_glyphs(page: fitz.Page) -> None:
    _write_broken(page, (ENGLISH + "###### ") * 8, PRIVATE_USE)


def missing_glyphs(page: fitz.Page) -> None:
    """Font nhúng không có chữ Việt có dấu, nên các chữ đó đọc ra thành ký tự NUL."""
    page.insert_font(fontname="F0", fontbuffer=fitz.Font("helv").buffer)
    assert page.insert_textbox(FULL, VIETNAMESE * 12, fontname="F0", fontsize=10) >= 0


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
        replacement_characters,
        private_use_glyphs,
        missing_glyphs,
    ],
    ids=[
        "two_columns",
        "vietnamese_columns",
        "columns_with_title",
        "replacement",
        "private_use",
        "missing_glyphs",
    ],
)
async def test_complex_page_is_replaced_by_ocr(draw):
    ocr = FakeOCR()
    result = await read(ocr, draw)

    assert ocr.calls == ["Page 1"]
    assert result.ocr_used is True
    assert result.text == "Chữ từ OCR."


@pytest.mark.parametrize(
    "codepoint", [REPLACEMENT, PRIVATE_USE], ids=["replacement", "private_use"]
)
def test_broken_sample_really_contains_the_character(codepoint):
    with fitz.open(stream=make_pages(lambda page: _write_broken(page, "a # b", codepoint))) as doc:
        assert chr(codepoint) in doc[0].get_text()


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
