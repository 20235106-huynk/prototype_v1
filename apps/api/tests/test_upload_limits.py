"""File nhỏ nhưng bung ra rất lớn phải bị chặn trước khi giải mã, và báo 422 dễ hiểu."""

import io
import struct
import zipfile
import zlib

import fitz
import httpx
import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from PIL import Image

from app.domains.curricula import extraction
from app.domains.materials import images as material_images
from app.domains.materials import office_zip, parser
from tests.sample_files import DOCX_TYPE, PPTX_TYPE, make_docx, make_image, make_pdf, make_pptx

UPLOAD = "/api/v1/materials/upload"
LINE = "Newton's second law links net force, mass and acceleration of a body. "


def _png_claiming(width: int, height: int) -> bytes:
    """PNG vài chục byte tự nhận kích thước rất lớn."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = zlib.compress(bytes(100))
    signature = bytes.fromhex("89504e470d0a1a0a")
    return signature + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


def _add_part(office_file: bytes, name: str, data: bytes) -> bytes:
    buffer = io.BytesIO(office_file)
    with zipfile.ZipFile(buffer, "a", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, data)
    return buffer.getvalue()


def _zip(data: bytes, compression: int = zipfile.ZIP_DEFLATED) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression) as archive:
        archive.writestr("part.bin", data)
    return buffer.getvalue()


async def _upload(
    client: httpx.AsyncClient, headers: dict[str, str], *files: tuple[str, bytes, str]
) -> httpx.Response:
    return await client.post(UPLOAD, headers=headers, files=[("files", file) for file in files])


# --- Ảnh chụp ---


@pytest.mark.parametrize("size", [(9000, 9000), (20_000, 20_000)])
@pytest.mark.parametrize("count", [1, 2])
async def test_photo_with_too_many_pixels_is_rejected(
    client: httpx.AsyncClient, user_headers: dict[str, str], size: tuple[int, int], count: int
):
    photo = ("trang.png", _png_claiming(*size), "image/png")

    response = await _upload(client, user_headers, *[photo] * count)

    assert response.status_code == 422
    assert "tối đa 65 triệu điểm ảnh" in response.json()["detail"]


async def test_broken_single_photo_is_rejected(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    response = await _upload(client, user_headers, ("trang.jpg", b"not an image", "image/jpeg"))

    assert response.status_code == 422
    assert "bị hỏng" in response.json()["detail"]


async def test_preview_of_a_truncated_photo_is_not_a_server_error(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    data = make_image((800, 600), image_format="JPEG")
    created = await _upload(client, user_headers, ("trang.jpg", data[: len(data) // 2], "image/jpeg"))
    assert created.status_code == 201

    preview = await client.get(
        f"/api/v1/materials/{created.json()['id']}/pages/1/preview", headers=user_headers
    )

    assert preview.status_code == 422


@pytest.mark.parametrize("size", [(4032, 3024), (8160, 6144), (9248, 6936)])
def test_phone_photos_are_accepted(size: tuple[int, int]):
    # Ảnh xám cho nhẹ; xoay 90 độ như ảnh chụp dọc.
    exif = Image.Exif()
    exif[0x0112] = 6
    buffer = io.BytesIO()
    Image.new("L", size, 200).save(buffer, format="JPEG", exif=exif)

    image = material_images.load_upright(buffer.getvalue())

    assert image.mode == "RGB"
    assert image.height > image.width >= 3000  # vẫn đủ nét để đọc chữ


def test_transparent_photo_gets_a_white_background():
    buffer = io.BytesIO()
    Image.new("RGBA", (20, 10), (255, 0, 0, 0)).save(buffer, format="PNG")

    image = material_images.load_upright(buffer.getvalue())

    assert (image.mode, image.getpixel((0, 0))) == ("RGB", (255, 255, 255))


# --- PDF ---


def _pdf_with_mask(width: str, height: str) -> bytes:
    """Hình 400 x 300 có mặt nạ trong suốt khai kích thước tùy ý."""
    picture = Image.new("RGBA", (400, 300), (255, 0, 0, 255))
    picture.paste((0, 0, 255, 120), (50, 50, 200, 200))
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_textbox(fitz.Rect(50, 40, 545, 130), LINE, fontsize=11)
    page.insert_image(fitz.Rect(50, 200, 350, 425), stream=buffer.getvalue())
    smask = page.get_images(full=True)[0][1]
    assert smask
    doc.xref_set_key(smask, "Width", width)
    doc.xref_set_key(smask, "Height", height)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.mark.parametrize(
    ("width", "height", "kept"),
    [("400", "300", 1), ("800", "600", 0), ("null", "300", 0)],
)
def test_pdf_mask_size_is_checked_before_decoding(
    monkeypatch: pytest.MonkeyPatch, width: str, height: str, kept: int
):
    monkeypatch.setattr(material_images, "MAX_PIXELS", 200_000)

    assert len(parser._read_pdf_images(_pdf_with_mask(width, height), 1, 1)) == kept


def test_mask_is_checked_again_when_normalizing(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(material_images, "MAX_PIXELS", 200_000)
    picture = Image.new("RGB", (400, 300), "white")
    picture.paste((200, 0, 0), (50, 50, 200, 200))
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")

    def select(mask: bytes) -> list:
        return material_images.select_images(
            [material_images.RawImage(buffer.getvalue(), 1, 0, mask)]
        )

    assert len(select(make_image((400, 300)))) == 1
    assert select(make_image((500, 500))) == []


async def test_scanned_page_with_a_huge_picture_is_rejected(
    client: httpx.AsyncClient, user_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(parser, "MAX_PAGE_IMAGE_PIXELS", 10_000)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(page.rect, stream=make_image((400, 300)))

    response = await _upload(client, user_headers, ("scan.pdf", doc.tobytes(), "application/pdf"))

    assert response.status_code == 422
    assert "Trang 1 có hình quá lớn" in response.json()["detail"]


def test_huge_page_is_drawn_smaller(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(material_images, "MAX_PIXELS", 1_000_000)
    doc = fitz.open()
    pixmap = parser._draw_page(doc.new_page(width=14_000, height=14_000), 150 / 72)

    assert 900_000 < pixmap.width * pixmap.height < 1_010_000


def test_preview_of_a_very_tall_page_stays_small():
    doc = fitz.open()
    doc.new_page(width=10, height=14_000)

    data = parser.render_preview(filename="a.pdf", content=doc.tobytes(), page=1)

    assert Image.open(io.BytesIO(data)).height <= parser.PREVIEW_WIDTH * 3 + 1


async def test_normal_scan_is_still_read(client: httpx.AsyncClient, user_headers: dict[str, str]):
    response = await _upload(client, user_headers, ("scan.pdf", make_pdf([""]), "application/pdf"))

    assert response.status_code == 201


# --- DOCX, PPTX, XLSX ---


@pytest.mark.parametrize(
    ("name", "data", "mime"),
    [("a.docx", make_docx([LINE]), DOCX_TYPE), ("a.pptx", make_pptx([("Mở đầu", "")]), PPTX_TYPE)],
)
async def test_office_bomb_is_rejected(
    client: httpx.AsyncClient, user_headers: dict[str, str], name: str, data: bytes, mime: str
):
    bomb = _add_part(data, "extra.xml", b"<a>" + b" " * office_zip.MAX_XML_BYTES)
    assert len(bomb) < 1_000_000

    response = await _upload(client, user_headers, (name, bomb, mime))

    assert response.status_code == 422
    assert "quá lớn sau khi giải nén" in response.json()["detail"]


def test_total_and_xml_limits_are_separate(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(office_zip, "MAX_UNZIPPED_BYTES", 2000)
    monkeypatch.setattr(office_zip, "MAX_XML_BYTES", 1000)

    office_zip.check_unzipped_size(_zip(b"PNG" + b"a" * 1900))
    office_zip.check_unzipped_size(_zip(b"<a>" + b"a" * 900))
    utf16_xml = ("<a>" + "a" * 600).encode("utf-16")
    for data in (b"PNG" + b"a" * 2000, b"<a>" + b"a" * 1000, utf16_xml):
        with pytest.raises(office_zip.UnzippedTooLargeError):
            office_zip.check_unzipped_size(_zip(data))


def test_zip_that_lies_about_its_size_is_rejected():
    # zipfile dừng đọc ở dung lượng khai trong zip, nên file này vẫn "đọc được" 1.000 byte.
    declared, real = b"a" * 1000, b"a" * 100_000
    data = bytearray(_zip(real))
    central = data.index(b"PK" + bytes([1, 2]))
    for crc_at, size_at in ((14, 22), (central + 16, central + 24)):
        struct.pack_into("<I", data, crc_at, zlib.crc32(declared))
        struct.pack_into("<I", data, size_at, len(declared))
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.read("part.bin") == declared

    with pytest.raises(zipfile.BadZipFile):
        office_zip.check_unzipped_size(bytes(data))


def test_unusual_zip_compression_is_rejected():
    with pytest.raises(zipfile.BadZipFile):
        office_zip.check_unzipped_size(_zip(b"a" * 100, zipfile.ZIP_BZIP2))


def _xlsx(cells: dict[tuple[int, int], str]) -> bytes:
    book = Workbook()
    for (row, column), value in cells.items():
        book.active.cell(row, column, value)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (_xlsx({(1, 1): "Bài 1", (1_048_576, 1): "x"}), "tính cả hàng trống"),
        (_xlsx({(1, 1): "Bài 1", (1, 201): "x"}), "hơn 200 cột"),
    ],
)
async def test_oversized_sheet_is_rejected(data: bytes, message: str):
    with pytest.raises(HTTPException) as error:
        await extraction.read_source("a.xlsx", data)

    assert error.value.status_code == 422
    assert message in error.value.detail


async def test_xlsx_bomb_is_rejected():
    bomb = _add_part(
        _xlsx({(1, 1): "a"}), "extra.xml", b"<a>" + b" " * office_zip.MAX_XML_BYTES
    )

    with pytest.raises(HTTPException) as error:
        await extraction.read_source("a.xlsx", bomb)

    assert error.value.status_code == 422
    assert "quá lớn sau khi giải nén" in error.value.detail


async def test_xlsx_with_too_much_text_is_rejected(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(extraction, "MAX_SHEET_CHARS", 1000)
    # Các ô dùng chung một chuỗi trong file.
    data = _xlsx({(row, 1): "x" * 300 for row in range(1, 5)})

    with pytest.raises(HTTPException) as error:
        await extraction.read_source("a.xlsx", data)

    assert error.value.status_code == 422
    assert "quá nhiều chữ" in error.value.detail


async def test_xlsx_within_limits_keeps_far_cells():
    data = _xlsx({(1, 1): "Bài 1", (3000, 200): "Bài cuối"})

    text = await extraction.read_source("a.xlsx", data)

    assert "Bài 1" in text and "Bài cuối" in text
