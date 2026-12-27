"""File nhỏ nhưng bung ra rất lớn phải bị chặn trước khi giải mã, và báo 422 dễ hiểu."""

import io
import math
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


# 7000 x 7000 vẫn được nhận nếu là JPEG.
@pytest.mark.parametrize("size", [(7000, 7000), (20_000, 20_000)])
@pytest.mark.parametrize("count", [1, 2])
async def test_photo_with_too_many_pixels_is_rejected(
    client: httpx.AsyncClient, user_headers: dict[str, str], size: tuple[int, int], count: int
):
    photo = ("trang.png", _png_claiming(*size), "image/png")

    response = await _upload(client, user_headers, *[photo] * count)

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert "65 triệu điểm ảnh với ảnh JPG, 40 triệu với định dạng khác" in detail


def test_oversized_jpeg_photo_is_rejected(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(material_images, "MAX_PIXELS", 10_000)
    monkeypatch.setattr(material_images, "MAX_JPEG_PHOTO_PIXELS", 40_000)

    assert material_images.open_photo(make_image((200, 200), image_format="JPEG"))
    for size, image_format in (((201, 200), "JPEG"), ((101, 100), "PNG")):
        with pytest.raises(material_images.ImageTooLargeError):
            material_images.open_photo(make_image(size, image_format=image_format))


async def test_heic_photo_renamed_to_jpg_is_reported_as_unsupported(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    heic = b"\x00\x00\x00\x18ftypheic" + bytes(100)

    response = await _upload(client, user_headers, ("trang.jpg", heic, "image/jpeg"))

    assert response.status_code == 422
    assert "chưa hỗ trợ (HEIC hoặc AVIF)" in response.json()["detail"]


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


def _jpx(size: tuple[int, int], **options) -> bytes:
    buffer = io.BytesIO()
    Image.new("L", size, 128).save(buffer, format="JPEG2000", **options)
    return buffer.getvalue()


def _pdf_with_jpx(jpx: bytes, *, as_mask: bool) -> bytes:
    """PDF khai 400 x 300 cho hình hoặc mặt nạ, bất kể kích thước thật của luồng JPEG 2000."""
    doc = fitz.open(stream=_pdf_with_mask("400", "300"))
    picture, smask = doc[0].get_images(full=True)[0][:2]
    target = smask if as_mask else picture
    doc.update_object(
        target,
        "<</Type/XObject/Subtype/Image/Width 400/Height 300"
        "/ColorSpace/DeviceGray/BitsPerComponent 8>>",
    )
    doc.update_stream(target, jpx, compress=False)
    doc.xref_set_key(target, "Filter", "/JPXDecode")
    return doc.tobytes()


@pytest.mark.parametrize("as_mask", [True, False])
@pytest.mark.parametrize("options", [{}, {"no_jp2": True}])
def test_real_jpx_size_is_used_instead_of_the_declared_one(
    monkeypatch: pytest.MonkeyPatch, as_mask: bool, options: dict
):
    monkeypatch.setattr(material_images, "MAX_PIXELS", 200_000)
    monkeypatch.setattr(parser, "MAX_PAGE_IMAGE_PIXELS", 200_000)
    honest = _pdf_with_jpx(_jpx((400, 300), **options), as_mask=as_mask)
    lying = _pdf_with_jpx(_jpx((800, 600), **options), as_mask=as_mask)

    # Hình xám một màu bị bộ lọc hình bỏ, nên đếm trước bước lọc.
    assert len(parser._pdf_raw_images(honest, 1, 1)) == 1
    assert parser._pdf_raw_images(lying, 1, 1) == []
    assert parser.render_preview(filename="a.pdf", content=honest, page=1)
    with pytest.raises(HTTPException) as error:
        parser.render_preview(filename="a.pdf", content=lying, page=1)
    assert "hình quá lớn" in error.value.detail


def test_invisible_picture_is_checked_before_decoding(monkeypatch: pytest.MonkeyPatch):
    doc = fitz.open()
    page = doc.new_page()
    xref = page.insert_image(fitz.Rect(50, 200, 350, 425), stream=make_image((400, 300)))
    # Độ đục 0: get_image_info không thấy hình này nhưng get_image_rects vẫn giải mã nó.
    resources = int(doc.xref_get_key(page.xref, "Resources")[1].split()[0])
    doc.xref_set_key(resources, "ExtGState", "<</G <</ca 0/CA 0>>>>")
    contents = page.get_contents()[0]
    doc.update_stream(contents, b"/G gs " + doc.xref_stream(contents))
    data = doc.tobytes()
    decoded: list[int] = []
    get_image_rects = fitz.Page.get_image_rects

    def spy(page: fitz.Page, xref: int, *args, **kwargs):
        decoded.append(xref)
        return get_image_rects(page, xref, *args, **kwargs)

    monkeypatch.setattr(fitz.Page, "get_image_rects", spy)
    assert fitz.open(stream=data)[0].get_image_info() == []

    parser._pdf_raw_images(data, 1, 1)
    assert decoded == [xref]

    decoded.clear()
    monkeypatch.setattr(material_images, "MAX_PIXELS", 100_000)
    parser._pdf_raw_images(data, 1, 1)
    assert decoded == []


@pytest.mark.parametrize(("size", "accepted"), [((400, 300), True), ((800, 600), False)])
def test_page_with_jpx_has_a_lower_picture_limit(
    monkeypatch: pytest.MonkeyPatch, size: tuple[int, int], accepted: bool
):
    monkeypatch.setattr(material_images, "MAX_PIXELS", 200_000)
    monkeypatch.setattr(parser, "MAX_PAGE_IMAGE_PIXELS", 1_000_000)
    jpx = _pdf_with_jpx(_jpx(size), as_mask=False)
    doc = fitz.open()
    doc.new_page().insert_image(fitz.Rect(50, 200, 350, 425), stream=make_image((800, 600)))

    assert parser.render_preview(filename="a.pdf", content=doc.tobytes(), page=1)
    if accepted:
        assert parser.render_preview(filename="a.pdf", content=jpx, page=1)
        return
    with pytest.raises(HTTPException) as error:
        parser.render_preview(filename="a.pdf", content=jpx, page=1)
    assert "hình quá lớn" in error.value.detail


def test_document_is_searched_for_jpx_only_once(monkeypatch: pytest.MonkeyPatch):
    calls: list[int] = []
    find_limit = parser._page_image_limit

    def spy(doc: fitz.Document) -> int:
        calls.append(1)
        return find_limit(doc)

    monkeypatch.setattr(parser, "_page_image_limit", spy)

    assert len(parser._scan_pdf(make_pdf(["", "", ""]), 1, 3)) == 3
    assert len(calls) == 1


def test_jpx_size_cannot_be_hidden():
    real = _jpx((800, 600), no_jp2=True)
    decoy = _jpx((40, 30), no_jp2=True)

    assert material_images.jpx_pixels(decoy[:51] + real) == 800 * 600
    assert material_images.jpx_pixels(real[:20]) == math.inf
    assert material_images.jpx_pixels(b"") == math.inf


def test_jpx_with_more_channels_counts_as_more_pixels():
    buffer = io.BytesIO()
    Image.new("RGBA", (400, 300)).save(buffer, format="JPEG2000", no_jp2=True)

    assert material_images.jpx_pixels(buffer.getvalue()) == pytest.approx(400 * 300 * 4 / 3)


def test_pdf_mask_size_can_be_a_reference(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(material_images, "MAX_PIXELS", 200_000)
    doc = fitz.open(stream=_pdf_with_mask("400", "300"))
    smask = doc[0].get_images(full=True)[0][1]
    width = doc.get_new_xref()
    doc.xref_set_key(smask, "Width", f"{width} 0 R")

    for value, kept in (("400", 1), ("800", 0), ("null", 0)):
        doc.update_object(width, value)
        assert len(parser._pdf_raw_images(doc.tobytes(), 1, 1)) == kept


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
    page = doc.new_page(width=14_000, height=14_000)
    pixmap = parser._draw_page(page, 150 / 72, parser.MAX_PAGE_IMAGE_PIXELS)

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


@pytest.mark.parametrize("item", [b"<p/>", b'<p a="1" b="2" c="3"/>'])
def test_number_of_xml_items_is_limited(monkeypatch: pytest.MonkeyPatch, item: bytes):
    monkeypatch.setattr(office_zip, "MAX_XML_ITEMS", 300)
    per_item = max(item.count(b"<"), item.count(b"="))
    allowed = 300 // per_item

    office_zip.check_unzipped_size(_zip(item * allowed))
    office_zip.check_unzipped_size(_zip(b"PNG" + item * 1000))  # không phải XML
    with pytest.raises(office_zip.UnzippedTooLargeError):
        office_zip.check_unzipped_size(_zip(item * (allowed + 1)))


def _xml(encoding: str) -> bytes:
    return f'<?xml version="1.0" encoding="{encoding}"?><a/>'.encode()


@pytest.mark.parametrize(
    "data",
    [
        _xml("UTF-8"),
        _xml("utf-8").replace(b'"', b"'"),
        '<?xml version="1.0" encoding="UTF-16"?><a/>'.encode("utf-16"),
        b"\xef\xbb\xbf" + _xml("UTF-8"),
        b'<?xml version="1.0"?><a encoding="UTF-7"/>',
        b"<a/>",
        *(_xml(name) for name in ("utf8", "US-ASCII", "ISO-8859-1", "iso-8859-15", "Windows-1258")),
    ],
)
def test_office_xml_encodings_are_accepted(data: bytes):
    office_zip.check_unzipped_size(_zip(data))


@pytest.mark.parametrize(
    "data",
    [
        _xml("UTF-7"),
        _xml("utf-7").replace(b'"', b"'"),
        _xml("UTF-7").replace(b"encoding=", b"\n encoding = "),
        _xml("JAVA"),
        _xml("iso-2022-jp"),
        _xml("windows-1252-utf-7"),
        # Phần khai dài hơn khối đọc đầu tiên.
        _xml("UTF-7").replace(b" encoding", b" " * 70_000 + b"encoding"),
    ],
)
def test_other_xml_encodings_are_rejected(data: bytes):
    with pytest.raises(zipfile.BadZipFile):
        office_zip.check_unzipped_size(_zip(data))


async def test_docx_in_utf7_is_rejected(client: httpx.AsyncClient, user_headers: dict[str, str]):
    # "+ADw-" là dấu "<" trong UTF-7, bộ đếm thẻ không thấy.
    bomb = _add_part(make_docx([LINE]), "extra.xml", _xml("UTF-7") + b"+ADw-p/>" * 1000)

    response = await _upload(client, user_headers, ("a.docx", bomb, DOCX_TYPE))

    assert response.status_code == 422
    assert "không đúng định dạng" in response.json()["detail"]


async def test_docx_with_too_many_tags_is_rejected(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    data = b"<a>" + b"<p/>" * office_zip.MAX_XML_ITEMS
    assert len(data) < office_zip.MAX_XML_BYTES
    bomb = _add_part(make_docx([LINE]), "extra.xml", data)

    response = await _upload(client, user_headers, ("a.docx", bomb, DOCX_TYPE))

    assert response.status_code == 422
    assert "quá lớn sau khi giải nén" in response.json()["detail"]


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
