"""Lấy, chuẩn hóa và lọc hình gốc trong tài liệu (phần PyMuPDF nằm ở parser.py)."""

import hashlib
import io
import math
import re
import struct
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from docx.document import Document as DocxDocument
from docx.oxml.ns import qn
from PIL import Image, ImageOps, UnidentifiedImageError
from pptx.presentation import Presentation as PptxPresentation
from pptx.shapes.group import GroupShape

MIN_SIDE = 120
MIN_AREA = 30_000
MAX_RATIO = 8
MAX_SIDE = 2000
# Ảnh nén rất nhỏ có thể bung ra hàng GB, nên chặn trước khi giải nén.
MAX_PIXELS = 40_000_000
# Ảnh chụp trang sách: máy 50 MP cho ảnh 8160 x 6144, máy 64 MP cho 9248 x 6936. Mức này chỉ
# dành cho JPEG vì JPEG giải mã được ở nửa kích thước; ảnh PNG cỡ này tốn hơn 700 MB RAM.
MAX_JPEG_PHOTO_PIXELS = 65_000_000
# JPEG lớn hơn mức này được giải mã ở nửa kích thước: vẫn đủ nét để đọc chữ, tốn 1/4 RAM.
_HALF_SIZE_PIXELS = 25_000_000
# Hình lặp trên từ ngần này trang là logo, hình trang trí đầu/cuối trang.
LOGO_PAGES = 3
MAX_IMAGES = 60
_SINGLE_COLOR_RATIO = 0.998
# Ảnh JPEG của nhiều điện thoại có kèm ảnh phụ, Pillow gọi là MPO.
_JPEG_FORMATS = ("JPEG", "MPO")
# Không để Pillow mở EPS (gọi Ghostscript) hay định dạng lạ; EMF/WMF cũng không vẽ được.
_FORMATS = ("PNG", "JPEG", "GIF", "BMP", "TIFF", "WEBP", "PPM")


@dataclass
class RawImage:
    """Hình chưa xử lý. `offset` là số ký tự (không tính khoảng trắng) đứng trước hình
    trong trang (với DOCX là cả tài liệu), dùng để tìm mục gần nhất."""

    data: bytes
    page: int | None
    offset: int
    mask: bytes | None = None


@dataclass
class ExtractedImage:
    data: bytes  # PNG đã chuẩn hóa
    width: int
    height: int
    page: int | None
    offset: int


class ImageTooLargeError(ValueError):
    """Ảnh có quá nhiều điểm ảnh, không được giải mã."""


class UnsupportedImageError(ValueError):
    """Ảnh HEIC, AVIF: không hỏng nhưng chưa đọc được."""


def open_image(content: bytes, max_jpeg_pixels: int | None = None) -> Image.Image:
    """Chỉ đọc phần đầu file để biết định dạng và kích thước, chưa giải mã điểm ảnh.

    Ảnh tối đa MAX_PIXELS; `max_jpeg_pixels` là mức riêng cho JPEG.
    """
    try:
        image = Image.open(io.BytesIO(content), formats=_FORMATS)
    except Image.DecompressionBombError as error:
        raise ImageTooLargeError from error
    except UnidentifiedImageError as error:
        if content[4:8] == b"ftyp":  # phần đầu của HEIC, AVIF; file có thể đã bị đổi đuôi
            raise UnsupportedImageError from error
        raise
    is_jpeg = image.format in _JPEG_FORMATS
    max_pixels = max_jpeg_pixels if max_jpeg_pixels and is_jpeg else MAX_PIXELS
    if image.width * image.height > max_pixels:
        raise ImageTooLargeError
    return image


def open_photo(content: bytes) -> Image.Image:
    """Như open_image, với mức cao hơn cho ảnh JPEG chụp bằng điện thoại."""
    return open_image(content, MAX_JPEG_PHOTO_PIXELS)


def jpx_pixels(data: bytes) -> float:
    """Số điểm ảnh của luồng JPEG 2000, lấy từ đoạn SIZ; không thấy thì coi là quá lớn.

    RAM tăng theo số kênh màu, nên hình 4 hay 5 kênh được quy về số điểm của hình 3 kênh.

    Lấy số lớn nhất trong mọi đoạn giống SIZ, để đoạn giả chèn phía trước không che được số thật.
    """
    sizes = []
    for marker in re.finditer(rb"\xff\x51", data):
        segment = data[marker.end() : marker.end() + 38]
        if len(segment) < 38:
            continue
        length, right, bottom, left, top, channels = struct.unpack(">H2x4I16xH", segment)
        if length == 38 + 3 * channels:
            sizes.append((right - left) * (bottom - top) * max(1, channels / 3))
    return max(sizes, default=math.inf)


def load_upright(content: bytes) -> Image.Image:
    """Mở ảnh, xoay theo EXIF (ảnh điện thoại) và đổ nền trắng cho vùng trong suốt."""
    image = open_photo(content)
    if image.width * image.height > _HALF_SIZE_PIXELS:
        image.draft(None, (image.width // 2, image.height // 2))  # chỉ có tác dụng với JPEG
    image = ImageOps.exif_transpose(image)
    if not image.has_transparency_data:
        image = image.convert("RGB")
        image.info.clear()  # không chép EXIF, ICC sang ảnh mới
        return image
    image = image.convert("RGBA")
    background = Image.new("RGBA", image.size, "white")
    background.alpha_composite(image)
    return background.convert("RGB")


def text_length(text: str) -> int:
    return sum(1 for char in text if char.isprintable() and not char.isspace())


def _normalize(data: bytes, mask: bytes | None) -> tuple[bytes, int, int] | None:
    """PNG RGB nền trắng; None nếu không đọc được hoặc không đáng đưa lên slide."""
    try:
        with open_image(data) as probe:
            short, long = sorted(probe.size)
        if short < MIN_SIDE or short * long < MIN_AREA or long > short * MAX_RATIO:
            return None
        image = load_upright(data)
        if mask:
            alpha = open_image(mask).convert("L")
            white = Image.new("RGB", image.size, "white")
            image = Image.composite(image, white, alpha.resize(image.size))
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        # Gộp các sắc độ sát nhau để nhiễu nén không làm mảng một màu thành "nhiều màu".
        colors = image.point(lambda value: value & 0xF8).getcolors(maxcolors=32**3)
        if max(count for count, _ in colors) > _SINGLE_COLOR_RATIO * image.width * image.height:
            return None
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
    except Exception:
        return None
    return buffer.getvalue(), image.width, image.height


def select_images(raws: list[RawImage], pages: set[int] | None = None) -> list[ExtractedImage]:
    """Chuẩn hóa, bỏ logo, giữ một bản mỗi hình. `raws` nên gồm cả tài liệu để nhận ra logo;
    `pages` giới hạn kết quả trong các trang đang đọc."""
    done: dict[tuple[bytes, bytes | None], tuple[bytes, int, int] | None] = {}
    seen_on: dict[bytes, set[int]] = {}
    kept: dict[bytes, ExtractedImage] = {}
    for raw in raws:
        key = (raw.data, raw.mask)
        if key not in done:
            done[key] = _normalize(raw.data, raw.mask)
        if done[key] is None:
            continue
        data, width, height = done[key]
        digest = hashlib.sha256(data).digest()
        on_pages = seen_on.setdefault(digest, set())
        if raw.page is not None:
            on_pages.add(raw.page)
        if digest not in kept and (pages is None or raw.page in pages):
            kept[digest] = ExtractedImage(data, width, height, raw.page, raw.offset)
    return [img for digest, img in kept.items() if len(seen_on[digest]) < LOGO_PAGES][:MAX_IMAGES]


def nearest_section(image: ExtractedImage, sections: Sequence[Any]) -> str:
    """Mã mục cuối cùng bắt đầu phía trên hình, không có thì mục đầu tiên của trang.

    `sections` là các MaterialSection theo thứ tự đọc.
    """
    code, start = "", 0
    for section in sections:
        if image.page is not None and not (
            section.page_start is not None
            and section.page_start <= image.page <= section.page_end
        ):
            continue
        if not code or start < image.offset:
            code = section.section_code
        start += text_length(section.content)
    return code


def docx_images(doc: DocxDocument) -> list[RawImage]:
    """Ảnh theo thứ tự đoạn. Chữ trong bảng nằm cuối văn bản nên không cộng vào offset."""
    raws: list[RawImage] = []
    before = 0
    for block in doc.element.body.iterchildren():
        in_paragraph = block.tag == qn("w:p")
        for node in block.iter(qn("w:t"), qn("a:blip")):
            if node.tag == qn("w:t"):
                before += text_length(node.text or "") if in_paragraph else 0
                continue
            part = doc.part.related_parts.get(node.get(qn("r:embed")))
            if part is not None:
                raws.append(RawImage(data=part.blob, page=None, offset=before))
    return raws


def _picture_blobs(shape: Any) -> Iterator[bytes]:
    if isinstance(shape, GroupShape):
        for child in shape.shapes:
            yield from _picture_blobs(child)
        return
    try:
        blob = shape.image.blob
    except (AttributeError, KeyError, ValueError):  # không phải ảnh, hoặc ảnh chỉ liên kết
        return
    yield blob


def pptx_images(prs: PptxPresentation) -> list[RawImage]:
    raws: list[RawImage] = []
    for number, slide in enumerate(prs.slides, start=1):
        texts = [
            (shape.top or 0, text_length(shape.text_frame.text))
            for shape in slide.shapes
            if shape.has_text_frame
        ]
        for shape in slide.shapes:
            offset = text_length(f"## Slide {number}")
            offset += sum(length for top, length in texts if top < (shape.top or 0))
            raws.extend(RawImage(blob, number, offset) for blob in _picture_blobs(shape))
    return raws
