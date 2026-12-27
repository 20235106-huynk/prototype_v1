"""Test chọn trang PDF nào phải gửi OCR, trên PDF tạo ngay trong test."""

import asyncio
import textwrap
from itertools import zip_longest

import fitz
import pytest

from app.core.config import settings
from app.domains.materials import parser
from app.domains.materials.parser import DocumentProcessor, ProcessedMaterial
from tests.sample_files import make_image

ENGLISH = "The net force on a body equals its mass multiplied by its acceleration. "
VIETNAMESE = "Định luật II Newton: gia tốc của vật tỉ lệ thuận với lực tác dụng lên nó. "
REPLACEMENT, PRIVATE_USE = 0xFFFD, 0xE000
MATH = "Với mọi x ∈ ℝ: ∑ aᵢ ≤ √(n·∑ aᵢ²), ∫ f(x) dx ≥ 0, α + β ≠ π, Δ → ∞. "
LEFT = fitz.Rect(50, 100, 291, 780)
RIGHT = fitz.Rect(303, 100, 545, 780)
FULL = fitz.Rect(50, 100, 545, 780)
LINE_HEIGHT = 13
OCR_TEXT = "Chữ từ OCR. " * 200


@pytest.fixture(autouse=True)
def _real_ocr_mode(monkeypatch: pytest.MonkeyPatch):
    """Bật mock thì trang đã đủ chữ không được gửi; ở đây FakeOCR đã thay cho OCR thật."""
    monkeypatch.setattr(settings, "OCR_MOCK_MODE", False)


class FakeOCR:
    def __init__(self, reply: str = OCR_TEXT, error: Exception | None = None) -> None:
        self.reply, self.error = reply, error
        self.calls: list[str] = []

    async def extract_markdown_from_image(self, *, page_label: str, **_: object) -> str:
        self.calls.append(page_label)
        if self.error:
            raise self.error
        return self.reply


def _write(page: fitz.Page, rect: fitz.Rect, text: str, align: str = "left") -> None:
    """Vẽ bằng HTML vì PyMuPDF tự chọn font đủ tiếng Việt và ký hiệu toán.

    `rect` tính theo trang người đọc nhìn thấy, kể cả khi trang có /Rotate.
    """
    html = f'<p style="font-size: 10px; text-align: {align}">{text}</p>'
    spare_height, _ = page.insert_htmlbox(
        rect * page.derotation_matrix, html, scale_low=1, rotate=page.rotation
    )
    assert spare_height >= 0, "chữ không vừa khung"


def _write_cells(
    page: fitz.Page, top: float, left: str, right: str, *, by_row: bool = False
) -> float:
    """Hai ô chữ cạnh nhau, mỗi dòng một lệnh vẽ; trả về vị trí ngay dưới hai ô.

    `by_row`: ghi theo hàng ngang (trái, phải, trái, phải...) nên lớp chữ bị trộn.
    """
    middle = page.rect.width / 2
    columns = [
        [(x, top + n * LINE_HEIGHT, line) for n, line in enumerate(textwrap.wrap(text, 45))]
        for x, text in ((50, left), (middle + 8, right))
    ]
    rows = zip_longest(*columns) if by_row else columns
    for x, y, line in (cell for row in rows for cell in row if cell):
        _write(page, fitz.Rect(x, y, x + middle - 58, y + 2 * LINE_HEIGHT), line)
    return top + max(len(column) for column in columns) * LINE_HEIGHT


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


def mixed_columns(page: fitz.Page, sentence: str = ENGLISH) -> None:
    _write_cells(page, 60, sentence * 14, sentence * 14, by_row=True)


def mixed_columns_with_title(page: fitz.Page) -> None:
    title = fitz.Rect(150, 20, 445, 50)
    _write(page, title, "A centred title of the paper", "center")
    mixed_columns(page)


def exam_with_long_answers(page: fitz.Page) -> None:
    top = 40
    for number in range(1, 9):
        _write(page, fitz.Rect(50, top, 545, top + 26), f"Câu {number}. {VIETNAMESE}")
        top += LINE_HEIGHT
        for left, right in ("AB", "CD"):
            top = _write_cells(page, top, f"{left}. {VIETNAMESE}", f"{right}. {VIETNAMESE}")


def lesson_plan(page: fitz.Page) -> None:
    """Giáo án hai cột hoạt động GV / HS, không kẻ khung."""
    top = 40
    for _ in range(9):
        teacher, student = f"- GV yêu cầu: {VIETNAMESE * 2}", f"- HS trả lời: {VIETNAMESE * 2}"
        top = _write_cells(page, top, teacher, student) + 6


def bilingual_paragraphs(page: fitz.Page) -> None:
    top = 40
    for _ in range(9):
        top = _write_cells(page, top, VIETNAMESE * 2, ENGLISH * 2) + 6


def framed_table(page: fitz.Page) -> None:
    top = 40
    for _ in range(5):
        bottom = _write_cells(page, top, VIETNAMESE * 3, ENGLISH * 3) + 6
        for left, right in ((44, page.rect.width / 2), (page.rect.width / 2, page.rect.width - 44)):
            page.draw_rect(fitz.Rect(left, top, right, bottom) * page.derotation_matrix)
        top = bottom


def turned(draw, rotation: int):
    """Trang khổ ngang: nội dung vẽ xoay sẵn, /Rotate làm nó đứng lại khi xem."""

    def draw_turned(page: fitz.Page) -> None:
        page.set_rotation(rotation)
        draw(page)

    return draw_turned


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
        two_columns,
        lambda page: two_columns(page, VIETNAMESE),
        two_columns_with_title,
        exam_with_long_answers,
        lesson_plan,
        bilingual_paragraphs,
        table_with_long_cells,
        framed_table,
        turned(framed_table, 90),
        turned(framed_table, 270),
        figure_beside_text,
        two_short_lists,
        centred_heading,
        few_broken_characters,
    ],
    ids=[
        "one_column",
        "vietnamese",
        "math",
        "two_columns",
        "vietnamese_columns",
        "columns_with_title",
        "exam",
        "lesson_plan",
        "bilingual",
        "table",
        "framed_table",
        "framed_table_rotate_90",
        "framed_table_rotate_270",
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
        mixed_columns,
        lambda page: mixed_columns(page, VIETNAMESE),
        mixed_columns_with_title,
        turned(mixed_columns, 90),
        turned(mixed_columns, 270),
        replacement_characters,
        private_use_glyphs,
        missing_glyphs,
    ],
    ids=[
        "mixed_columns",
        "vietnamese_mixed_columns",
        "mixed_columns_with_title",
        "mixed_columns_rotate_90",
        "mixed_columns_rotate_270",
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
    assert result.text == OCR_TEXT.strip()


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
        content=make_pages(mixed_columns, mixed_columns, scan),
        page_range=(1, 3),
    )

    assert ocr.calls == ["Page 3", "Page 1"]
    assert "## Page 2" in result.text and "net force" in result.text


async def test_ocr_error_keeps_the_pdf_text_and_stops_optional_calls():
    ocr = FakeOCR(error=RuntimeError("OCR sập"))
    result = await read(ocr, mixed_columns, mixed_columns)

    assert ocr.calls == ["Page 1"]
    assert result.ocr_used is False
    assert {s["page_start"] for s in result.sections if "net force" in s["content"]} == {1, 2}


async def test_empty_ocr_answer_keeps_the_pdf_text():
    result = await read(FakeOCR(reply="  "), mixed_columns)

    assert result.ocr_used is False
    assert "net force" in result.text


async def test_much_shorter_ocr_answer_keeps_the_pdf_text():
    result = await read(FakeOCR(reply="Chỉ đọc được một câu."), mixed_columns)

    assert result.ocr_used is False
    assert "net force" in result.text


async def test_short_ocr_answer_still_replaces_broken_text():
    """Lớp chữ vỡ font thì độ dài của nó không nói lên điều gì."""
    result = await read(FakeOCR(reply="Chỉ đọc được một câu."), private_use_glyphs)

    assert result.text == "Chỉ đọc được một câu."


async def test_picture_too_large_to_draw_keeps_the_pdf_text(monkeypatch: pytest.MonkeyPatch):
    def with_picture(page: fitz.Page) -> None:
        mixed_columns(page)
        page.insert_image(fitz.Rect(50, 600, 350, 825), stream=make_image((400, 300)))

    monkeypatch.setattr(parser, "MAX_PAGE_IMAGE_PIXELS", 10_000)
    # Trang không vẽ được không được chiếm lượt OCR duy nhất.
    monkeypatch.setattr(settings, "OCR_MAX_PAGES", 1)
    ocr = FakeOCR()
    # Chọn sẵn khoảng trang, vì file dài hơn OCR_MAX_PAGES thì không được đọc ngay.
    content = make_pages(with_picture, mixed_columns)
    result = await DocumentProcessor(ocr).process(
        filename="bai.pdf", content=content, page_range=(1, 2)
    )

    assert ocr.calls == ["Page 2"]
    assert "net force" in result.text


async def test_drawing_error_keeps_the_pdf_text(monkeypatch: pytest.MonkeyPatch):
    def fail(*_: object) -> None:
        raise RuntimeError("MuPDF không vẽ được")

    monkeypatch.setattr(parser, "_draw_page", fail)
    ocr = FakeOCR()
    result = await read(ocr, mixed_columns)

    assert ocr.calls == []
    assert "net force" in result.text


async def test_mock_mode_keeps_real_text_and_still_mocks_scans(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "OCR_MOCK_MODE", True)
    content = make_pages(mixed_columns, private_use_glyphs, scan)
    result = await DocumentProcessor().process(filename="bai.pdf", content=content)

    mocked = {s["page_start"] for s in result.sections if "OCR Mock" in s["heading"]}
    assert mocked == {3}
    assert "net force" in result.text


async def test_pages_with_text_are_read_in_parallel_and_stay_in_order():
    class SlowOCR(FakeOCR):
        running = most = 0

        async def extract_markdown_from_image(self, *, page_label: str, **_: object) -> str:
            self.running += 1
            self.most = max(self.most, self.running)
            await asyncio.sleep(0.01)
            self.running -= 1
            return f"# {page_label}\n\n{OCR_TEXT}"

    ocr = SlowOCR()
    result = await read(ocr, *[mixed_columns] * 5)

    assert ocr.most == parser.OCR_CONCURRENCY
    headings = list(dict.fromkeys(s["heading"] for s in result.sections))
    assert headings == [f"Page {n}" for n in range(1, 6)]


async def test_ocr_error_on_a_scanned_page_still_fails():
    """Trang scan không có gì để giữ; báo lỗi sớm, không tốn tiền cho trang đã đủ chữ."""
    ocr = FakeOCR(error=RuntimeError("OCR sập"))
    with pytest.raises(RuntimeError):
        await read(ocr, mixed_columns, scan)

    assert ocr.calls == ["Page 2"]


async def test_hanging_ocr_keeps_the_pdf_text(monkeypatch: pytest.MonkeyPatch):
    class HangingOCR(FakeOCR):
        async def extract_markdown_from_image(self, *, page_label: str, **_: object) -> str:
            self.calls.append(page_label)
            await asyncio.Event().wait()
            raise AssertionError("không tới đây")

    monkeypatch.setattr(parser, "OPTIONAL_OCR_TIMEOUT_SEC", 0.01)
    ocr = HangingOCR()
    async with asyncio.timeout(10):
        result = await read(ocr, mixed_columns)

    assert ocr.calls == ["Page 1"]
    assert result.ocr_used is False
    assert "net force" in result.text
