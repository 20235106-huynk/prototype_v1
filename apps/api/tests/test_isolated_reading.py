"""Đọc file trong tiến trình con thật: kết quả như cũ, vượt RAM hay quá giờ thì báo 422."""

import asyncio
import io
import os
import time
import zlib
from pathlib import Path

import fitz
import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from PIL import Image

from app.domains.curricula import extraction
from app.domains.materials import isolated, parser
from tests.sample_files import make_docx, make_image, make_pdf, make_pptx

LINE = "Newton's second law links net force, mass and acceleration of a body. "
# Giữ bản thật, vì conftest thay _run_child bằng lệnh gọi thẳng.
run_child = isolated._run_child


@pytest.fixture(autouse=True)
def real_child(monkeypatch: pytest.MonkeyPatch, read_files_in_process: None) -> None:
    monkeypatch.setattr(isolated, "_run_child", run_child)


def _xlsx() -> bytes:
    book = Workbook()
    book.active.append(["Bài 1", 2])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _pdf_with_picture() -> bytes:
    picture = Image.new("RGB", (400, 300), "white")
    picture.paste((200, 0, 0), (50, 50, 200, 200))
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")
    with fitz.open(stream=make_pdf([LINE, ""])) as doc:
        doc[0].insert_image(fitz.Rect(50, 300, 350, 525), stream=buffer.getvalue())
        return doc.tobytes()


PDF = _pdf_with_picture()


@pytest.mark.parametrize(
    ("function", "args"),
    [
        (parser.pdf_page_count, (PDF,)),
        (parser.pages_to_ocr, (PDF, [1, 2])),
        (parser._scan_pdf, (PDF, 1, 2)),
        (parser._read_pdf_images, (PDF, 1, 2)),
        (parser._read_docx, (make_docx([LINE], [["a", "b"]]),)),
        (parser._read_pptx, (make_pptx([("Mở đầu", "ghi chú")]), None)),
        (extraction._read_xlsx, (_xlsx(),)),
    ],
    ids=lambda value: getattr(value, "__name__", ""),
)
async def test_child_returns_the_same_result(function, args):
    assert await isolated.run(function, *args) == function(*args)


async def test_photos_and_previews_go_through_the_child():
    pdf, photos = await isolated.run(parser.images_to_pdf, [make_image(), make_image()])

    assert len(photos) == 2
    preview = await isolated.run(parser.render_preview, filename="a.pdf", content=pdf, page=2)
    assert Image.open(io.BytesIO(preview)).width == parser.PREVIEW_WIDTH


async def test_reason_for_the_teacher_is_kept():
    with pytest.raises(HTTPException) as error:
        await isolated.run(parser.pdf_page_count, b"not a pdf")

    assert error.value.status_code == 422
    assert "bị hỏng" in error.value.detail


async def _assert_too_heavy(function, *args) -> None:
    with pytest.raises(HTTPException) as error:
        await isolated.run(function, *args)
    assert error.value.status_code == 422
    assert "File quá nặng" in error.value.detail


async def test_too_much_memory_is_reported():
    await _assert_too_heavy(bytearray, 2 * isolated.MEMORY_LIMIT)


async def test_slow_child_is_killed(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(isolated, "TIME_LIMIT_SEC", 0.5)
    start = time.monotonic()

    await _assert_too_heavy(time.sleep, 60)

    assert time.monotonic() - start < 20


async def test_cancelled_reading_makes_room_for_the_next_file():
    await isolated.run(int, "1")  # nạp xong thư viện rồi mới đo
    slow = [asyncio.create_task(isolated.run(time.sleep, 60)) for _ in range(isolated.MAX_CHILDREN)]
    await asyncio.sleep(1)
    for task in slow:
        task.cancel()
    await asyncio.gather(*slow, return_exceptions=True)

    start = time.monotonic()
    assert await isolated.run(int, "7") == 7

    assert time.monotonic() - start < 20


async def test_crashed_child_is_reported():
    await _assert_too_heavy(os._exit, 9)


async def test_other_errors_are_not_blamed_on_the_file():
    with pytest.raises(RuntimeError, match="ZeroDivisionError"):
        await isolated.run(divmod, 1, 0)


async def test_unexpected_types_from_the_child_are_refused():
    with pytest.raises(isolated.pickle.UnpicklingError):
        await isolated.run(Path, "a")


def _pdf_with_inline_picture(side: int) -> bytes:
    """Hình nằm thẳng trong nội dung trang: MuPDF giải mã nó mỗi lần đọc trang."""
    packer = zlib.compressobj()
    row = bytes(side * 3)
    data = b"".join(packer.compress(row) for _ in range(side)) + packer.flush()
    header = f"q 500 0 0 500 50 50 cm BI /W {side} /H {side} /CS /RGB /BPC 8 /F /Fl ID "
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((50, 50), "a")
        doc.update_stream(page.get_contents()[0], header.encode() + data + b"\nEI Q")
        return doc.tobytes()


async def test_huge_inline_picture_cannot_use_up_the_memory():
    content = _pdf_with_inline_picture(25_000)  # 1,8 GB sau khi giải nén
    assert len(content) < 5_000_000

    with pytest.raises(HTTPException) as error:
        await isolated.run(parser._scan_pdf, content, 1, 1)

    assert error.value.status_code == 422


@pytest.mark.parametrize(
    ("size", "image_format"), [((8000, 5000), "JPEG2000"), ((10_000, 9900), "PNG")]
)
async def test_largest_accepted_picture_fits_in_the_limit(size: tuple[int, int], image_format: str):
    buffer = io.BytesIO()
    Image.new("RGB", size, "blue").save(buffer, format=image_format)
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_image(page.rect, stream=buffer.getvalue())
        content = doc.tobytes()

    [(_, _, image)] = await isolated.run(parser._scan_pdf, content, 1, 1)

    red, _, blue = Image.open(io.BytesIO(image)).getpixel((600, 800))
    assert blue > 200 and red < 50  # hình có được vẽ, không phải trang trắng
