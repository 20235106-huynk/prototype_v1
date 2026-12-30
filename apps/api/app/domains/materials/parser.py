import asyncio
import io
import logging
import math
import re
import threading
import unicodedata
from collections import Counter
from collections.abc import Coroutine, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
import httpx
from docx import Document
from docx.document import Document as DocxDocument
from fastapi import HTTPException, status
from PIL import Image
from pptx import Presentation
from pptx.presentation import Presentation as PptxPresentation

from app.core.config import settings
from app.domains.materials import images as material_images
from app.domains.materials import isolated
from app.domains.materials.images import (
    ExtractedImage,
    ImageTooLargeError,
    RawImage,
    UnsupportedImageError,
    docx_images,
    jpx_pixels,
    load_upright,
    open_photo,
    pptx_images,
    select_images,
    text_length,
)
from app.domains.materials.ocr import OCRService
from app.domains.materials.office_zip import UnzippedTooLargeError, check_unzipped_size

logger = logging.getLogger(__name__)

TEXT_EXTENSIONS = {".txt", ".md"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
OFFICE_EXTENSIONS = {".docx", ".pptx"}
PDF_EXTENSIONS = {".pdf"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | IMAGE_EXTENSIONS | OFFICE_EXTENSIONS | PDF_EXTENSIONS
PAGED_EXTENSIONS = IMAGE_EXTENSIONS | PDF_EXTENSIONS | {".pptx"}

PREVIEW_WIDTH = 480
THUMBNAIL_WIDTH = 160
OCR_CONCURRENCY = 3
# Mỗi mục tốn một lần gọi LLM để tóm tắt. 500 mục là khoảng 1,5 triệu ký tự, tức một file Word
# chừng 800 trang; mục lục của ngần ấy mục cũng gần đầy ngữ cảnh của LLM lúc lên dàn ý.
MAX_SECTIONS = 500
SECTION_CHARS = 3000
MAX_TEXT_CHARS = MAX_SECTIONS * SECTION_CHARS
# Ghi vào PDF ghép từ ảnh chụp, để lúc OCR lấy lại đúng ảnh gốc thay vì vẽ lại trang.
_PHOTO_SET = "lecture-studio-photos"
# Tiêu đề do máy tự đặt, không phải tiêu đề thật của tài liệu.
_AUTO_HEADING = re.compile(r"(?:Page|Slide|Trang|Section)\s+\d+(?:\s*\(.*\))?", re.IGNORECASE)
SCAN_COVERAGE = 0.8
# Vẽ một trang PDF phải giải mã mọi hình trên trang. Trang A3 quét 600 dpi khoảng 70 triệu điểm.
MAX_PAGE_IMAGE_PIXELS = 100_000_000

# Các ngưỡng dưới đây quyết định trang nào đã có chữ vẫn gửi OCR. Đều là phỏng đoán, mới thử
# trên PDF tạo trong test. Gọi OCR tốn tiền GPU nên chọn mức khó bị gọi nhầm.
# Vỡ font: ký tự lạ đủ nhiều cả về số lượng lẫn tỉ lệ.
GARBLED_MIN_CHARS = 5
GARBLED_MIN_RATIO = 0.05
# Dòng ngắn hơn mức này (ô bảng, danh sách, nhãn trên hình) không dùng để xét hai cột.
COLUMN_MIN_CHARS_PER_LINE = 25
# Khe giữa hai cột được lệch khỏi giữa trang ngần này điểm PDF (lề trong, lề ngoài khác nhau).
COLUMN_MIDDLE_SLACK = 30
# Ngần này câu bị dòng của cột bên kia chen ngang thì coi là hai cột bị trộn.
MIXED_MIN_SENTENCES = 8
# Kết quả OCR ngắn hơn ngần này lần chữ gốc thì coi là đọc sót.
OCR_MIN_LENGTH_RATIO = 0.5
# Trang đã đủ chữ chỉ chờ OCR ngần này giây: giáo viên đang đợi tải tài liệu xong.
OPTIONAL_OCR_TIMEOUT_SEC = 60.0
_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0e-\x1f\x7f-\x9f]")
_CUT_POINTS = tuple(re.compile(p) for p in (r"\n[ \t]*\n", r"\n", r"[.!?…;]\s", r"\s"))
# PyMuPDF không an toàn khi nhiều luồng cùng gọi.
_FITZ_LOCK = threading.Lock()


@dataclass
class ProcessedMaterial:
    text: str
    page_count: int
    ocr_used: bool
    sections: list[dict[str, Any]]
    pages_read: list[dict[str, int]] = field(default_factory=list)
    # PDF dài hơn giới hạn và chưa chọn trang: chưa đọc chữ nào.
    needs_page_range: bool = False
    images: list[ExtractedImage] = field(default_factory=list)


def pages_in(ranges: list[dict[str, int]]) -> set[int]:
    return {n for r in ranges for n in range(r["page_start"], r["page_end"] + 1)}


def to_ranges(pages: set[int]) -> list[dict[str, int]]:
    """Gộp các trang liền nhau thành khoảng, tăng dần."""
    ranges: list[dict[str, int]] = []
    for number in sorted(pages):
        if ranges and number == ranges[-1]["page_end"] + 1:
            ranges[-1]["page_end"] = number
        else:
            ranges.append({"page_start": number, "page_end": number})
    return ranges


def inherit_headings(sections: list[dict[str, Any]], known: dict[int, str] | None = None) -> None:
    """Đầu trang không có tiêu đề riêng thì thuộc mục cuối của trang liền trước.

    `sections` phải xếp theo trang; `known` là tiêu đề cuối của các trang đã đọc từ trước.
    """
    last_heading = dict(known or {})
    current_page, at_page_top = None, False
    for section in sections:
        if section["page_start"] != current_page:
            current_page, at_page_top = section["page_start"], True
        parent = last_heading.get(current_page - 1, "")
        at_page_top = at_page_top and bool(_AUTO_HEADING.fullmatch(section["heading"]))
        if at_page_top and parent and not _AUTO_HEADING.fullmatch(parent):
            section["heading"] = parent
        last_heading[section["page_end"]] = section["heading"]


def _to_jpeg(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    return buffer.getvalue()


@contextmanager
def _reading_photo(name: str) -> Iterator[None]:
    try:
        yield
    except ImageTooLargeError as exc:
        jpeg_limit = material_images.MAX_JPEG_PHOTO_PIXELS // 1_000_000
        limit = material_images.MAX_PIXELS // 1_000_000
        raise _unreadable(
            f"{name} quá lớn, tối đa {jpeg_limit} triệu điểm ảnh với ảnh JPG, "
            f"{limit} triệu với định dạng khác. "
            "Vui lòng chụp ở độ phân giải thấp hơn hoặc thu nhỏ ảnh."
        ) from exc
    except UnsupportedImageError as exc:
        raise _unreadable(
            f"{name} có định dạng chưa hỗ trợ (HEIC hoặc AVIF). "
            "Vui lòng chuyển sang JPG hoặc PNG rồi tải lên."
        ) from exc
    except MemoryError:
        raise
    except Exception as exc:
        raise _unreadable(
            f"{name} bị hỏng, không mở được. Vui lòng chụp hoặc chọn lại."
        ) from exc


def images_to_pdf(images: list[bytes]) -> tuple[bytes, list[bytes]]:
    """Ghép ảnh thành một PDF (mỗi ảnh một trang); trả kèm ảnh JPEG đã chuẩn hóa để OCR."""
    jpegs: list[bytes] = []
    sizes: list[tuple[int, int]] = []
    for number, content in enumerate(images, start=1):
        with _reading_photo(f"Ảnh thứ {number}"):
            image = load_upright(content)
        jpegs.append(_to_jpeg(image))
        sizes.append(image.size)

    with _FITZ_LOCK:
        doc = fitz.open()
        doc.set_metadata({"subject": _PHOTO_SET})
        for jpeg, (width, height) in zip(jpegs, sizes, strict=True):
            page = doc.new_page(width=width, height=height)
            page.insert_image(page.rect, stream=jpeg)
        pdf = doc.tobytes()
        doc.close()
    return pdf, jpegs


def render_preview(*, filename: str, content: bytes, page: int) -> bytes:
    """Ảnh JPEG nhỏ của một trang PDF hoặc của ảnh đơn. Trang phải nằm trong file."""
    if Path(filename).suffix.lower() in IMAGE_EXTENSIONS:
        with _reading_photo("Ảnh"):
            image = load_upright(content)
        image.thumbnail((PREVIEW_WIDTH, PREVIEW_WIDTH * 3))
        return _to_jpeg(image)
    with _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc:
        pdf_page = doc.load_page(page - 1)
        width, height = pdf_page.rect.width, pdf_page.rect.height
        zoom = min(PREVIEW_WIDTH / width, PREVIEW_WIDTH * 3 / height)
        return _draw_page(pdf_page, zoom, _page_image_limit(doc)).tobytes("jpeg")


def render_thumbnails(content: bytes, first: int, last: int) -> list[bytes | None]:
    """Ảnh thu nhỏ của các trang `first` đến `last` trong PDF. Trang không vẽ được thì là None."""
    images: list[bytes | None] = []
    with _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc:
        limit = _page_image_limit(doc)
        for number in range(first, last + 1):
            try:
                page = doc.load_page(number - 1)
                width, height = page.rect.width, page.rect.height
                zoom = min(THUMBNAIL_WIDTH / width, THUMBNAIL_WIDTH * 3 / height)
                images.append(_draw_page(page, zoom, limit).tobytes("jpeg"))
            except MemoryError:
                raise
            except Exception:
                # Một trang hỏng không được làm mất ảnh của các trang khác.
                images.append(None)
    return images


def _unreadable(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)


def too_long() -> HTTPException:
    return _unreadable(
        "Tài liệu quá dài, không đọc hết được trong một lần. "
        "Vui lòng tách thành nhiều file, mỗi file vài chương."
    )


@contextmanager
def _reading(kind: str) -> Iterator[None]:
    """File hỏng làm thư viện đọc ném đủ loại lỗi; giáo viên cần một câu 422 dễ hiểu."""
    try:
        yield
    except (HTTPException, MemoryError):
        raise
    except Exception as exc:
        if "alloc" in str(exc):  # MuPDF báo hết RAM bằng lỗi thường: "malloc (N bytes) failed"
            raise MemoryError from exc
        raise _unreadable(
            f"File {kind} bị hỏng hoặc không đúng định dạng, không mở được. "
            "Vui lòng lưu lại file rồi tải lên."
        ) from exc


def check_office(content: bytes, kind: str) -> None:
    # Office đặt mật khẩu (và định dạng .doc/.ppt cũ) là file OLE, không phải zip.
    if content.startswith(_OLE_MAGIC):
        raise _unreadable(
            f"File {kind} đang đặt mật khẩu hoặc là định dạng Office cũ. "
            f"Vui lòng bỏ mật khẩu và lưu lại thành .{kind.lower()}."
        )
    try:
        check_unzipped_size(content)
    except UnzippedTooLargeError as exc:
        raise _unreadable(
            f"File {kind} quá lớn sau khi giải nén, không đọc được. "
            "Vui lòng bớt nội dung hoặc tách thành nhiều file."
        ) from exc


def pdf_page_count(content: bytes) -> int:
    """Số trang của PDF. File hỏng, có mật khẩu hoặc không có trang nào thì ném 422."""
    with _reading("PDF"), _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc:
        if doc.needs_pass:
            raise _unreadable("File PDF đang đặt mật khẩu. Vui lòng bỏ mật khẩu rồi tải lại.")
        if not len(doc):
            raise _unreadable("File PDF không có trang nào.")
        return len(doc)


def _read_docx(content: bytes) -> tuple[str, list[ExtractedImage]]:
    with _reading("DOCX"):
        check_office(content, "DOCX")
        doc = Document(io.BytesIO(content))
        text, raws = DocumentProcessor._extract_docx(doc), docx_images(doc)
    return text, select_images(raws)


def _read_pptx(
    content: bytes, page_range: tuple[int, int] | None
) -> tuple[list[str], list[ExtractedImage]]:
    with _reading("PPTX"):
        check_office(content, "PPTX")
        prs = Presentation(io.BytesIO(content))
        slides, raws = DocumentProcessor._extract_pptx(prs), pptx_images(prs)
    if not slides:
        raise _unreadable("File PPTX không có slide nào.")
    first, last = page_range or (1, len(slides))
    return slides, select_images(raws, set(range(first, last + 1)))


def _too_little_text(text: str) -> bool:
    return len(text) < settings.OCR_MIN_CHARS_PER_PAGE


def _has_garbled_text(text: str) -> bool:
    """Font thiếu bảng mã làm chữ đọc ra thành ký tự thay thế, vùng riêng hoặc điều khiển."""
    chars = "".join(text.split())
    garbled = sum(
        c == "\N{REPLACEMENT CHARACTER}" or unicodedata.category(c) in {"Co", "Cc"} for c in chars
    )
    return garbled >= GARBLED_MIN_CHARS and garbled >= GARBLED_MIN_RATIO * len(chars)


def _column_of(line: dict[str, Any], page: fitz.Page) -> str | None:
    """Cột chứa dòng chữ; None nếu dòng nằm dọc hoặc vắt ngang giữa trang."""
    # Tọa độ PyMuPDF trả về là của trang chưa xoay.
    rect = fitz.Rect(line["bbox"]) * page.rotation_matrix
    middle = page.rect.width / 2
    if rect.height > rect.width:
        return None
    if rect.x1 <= middle + COLUMN_MIDDLE_SLACK:
        return "left"
    if rect.x0 >= middle - COLUMN_MIDDLE_SLACK:
        return "right"
    return None


def _has_mixed_columns(page: fitz.Page) -> bool:
    """Lớp chữ có xen kẽ dòng của hai cột không, xét theo đúng thứ tự PyMuPDF đọc ra.

    Dấu hiệu: một câu đang dở ở cột này, đọc sang dòng của cột kia, rồi mới quay lại đọc tiếp.
    Hai cột đọc lần lượt, đáp án A/B cùng hàng hay bảng đọc từng ô không cắt ngang câu nào.
    """
    blocks = page.get_text("dict", flags=fitz.TEXTFLAGS_TEXT)["blocks"]
    last_text: dict[str, str] = {}  # dòng gần nhất của mỗi cột
    previous_column = None
    cut_sentences = 0
    for line in (line for block in blocks for line in block.get("lines", [])):
        text = "".join(span["text"] for span in line["spans"]).strip()
        column = _column_of(line, page)
        if column is None or len(text) < COLUMN_MIN_CHARS_PER_LINE:
            continue
        returns_to_column = column != previous_column and column in last_text
        if returns_to_column and text[0].islower() and last_text[column][-1] not in ".!?:;":
            cut_sentences += 1
        last_text[column] = text
        previous_column = column
    return cut_sentences >= MIXED_MIN_SENTENCES


def _needs_vision_ocr(page: fitz.Page, text: str) -> bool:
    """Trang scan, vỡ font hoặc bị trộn dòng của hai cột thì không nên dùng lớp chữ."""
    return _too_little_text(text) or _has_garbled_text(text) or _has_mixed_columns(page)


def _ocr_lost_text(text: str, markdown: str) -> bool:
    """OCR trả rỗng hoặc đọc sót nhiều. Trang vỡ font thì độ dài lớp chữ không đáng tin."""
    if not markdown.strip():
        return True
    shortest = OCR_MIN_LENGTH_RATIO * text_length(text)
    return not _has_garbled_text(text) and text_length(markdown) < shortest


def _drawn_images(page: fitz.Page) -> list[tuple]:
    """Ảnh thật sự được vẽ trên trang: nhiều PDF dùng chung một danh sách tài nguyên cho
    mọi trang, nếu tin danh sách đó thì hình nào cũng thành logo."""
    contents = page.read_contents()
    return [
        item
        for item in page.get_images(full=True)
        # item[9] khác 0: ảnh nằm trong Form XObject, lệnh vẽ không ở nội dung trang.
        if item[9] or re.search(rb"/" + re.escape(item[7].encode()) + rb"\s+Do\b", contents)
    ]


def _pdf_value(doc: fitz.Document, xref: int, key: str) -> str:
    """Giá trị của một khóa. PDF được phép ghi giá trị ở đối tượng khác ("12 0 R")."""
    _, value = doc.xref_get_key(xref, key)
    for _ in range(5):  # tham chiếu có thể trỏ vòng tròn
        reference = re.fullmatch(r"(\d+) \d+ R", value)
        if not reference:
            break
        value = doc.xref_object(int(reference[1])).strip()
    return value


def _may_be_jpx(filters: str) -> bool:
    return "JPX" in filters or " R" in filters  # " R": tên bộ lọc nằm ở đối tượng khác


def _stream_pixels(doc: fitz.Document, xref: int) -> float:
    """Số điểm ảnh khi giải mã một hình hoặc mặt nạ. xref 0 nghĩa là hình không có mặt nạ.

    Không biết chắc kích thước thì coi như quá lớn.
    """
    if not xref:
        return 0
    filters = _pdf_value(doc, xref, "Filter")
    # MuPDF giải mã JPEG 2000 theo kích thước trong luồng ảnh, bỏ qua Width và Height.
    if re.fullmatch(r"\[?\s*/JPXDecode\s*\]?", filters):
        return jpx_pixels(doc.xref_stream(xref))
    if _may_be_jpx(filters):
        return math.inf
    sides = [_pdf_value(doc, xref, key) for key in ("Width", "Height")]
    if not all(side.isdecimal() for side in sides):
        return math.inf
    return math.prod(int(side) for side in sides)


def _largest_image(page: fitz.Page, xrefs: Iterable[int]) -> float:
    """Số điểm ảnh lớn nhất trong các hình hiện trên trang và các hình, mặt nạ `xrefs`."""
    # get_image_info đọc kích thước thật mà không giải mã; get_images chỉ chép số khai trong PDF.
    pixels = [info["width"] * info["height"] for info in page.get_image_info()]
    pixels += [_stream_pixels(page.parent, xref) for xref in xrefs]
    return max(pixels, default=0)


def _page_image_limit(doc: fitz.Document) -> int:
    """Mức điểm ảnh của một hình khi vẽ trang. Phải duyệt cả tài liệu nên chỉ gọi một lần."""
    # Tìm trong mọi đối tượng vì get_images không thấy hình trong hoa văn nền và chú thích.
    xrefs = range(1, doc.xref_length())
    if any(_may_be_jpx(_pdf_value(doc, xref, "Filter")) for xref in xrefs):
        # JPEG 2000 tốn khoảng 15 byte RAM mỗi điểm ảnh, gấp mấy lần các kiểu nén khác.
        return min(material_images.MAX_PIXELS, MAX_PAGE_IMAGE_PIXELS)
    return MAX_PAGE_IMAGE_PIXELS


def _draw_page(page: fitz.Page, zoom: float, image_limit: int) -> fitz.Pixmap:
    """Vẽ trang thành ảnh. Trang khổ quá lớn thì vẽ nhỏ lại cho vừa MAX_PIXELS.

    `image_limit` lấy từ _page_image_limit.
    """
    masks = [item[1] for item in page.get_images(full=True)]
    if _largest_image(page, masks) > image_limit:
        raise _unreadable(
            f"Trang {page.number + 1} có hình quá lớn, không đọc được. "
            "Vui lòng quét lại ở độ phân giải thấp hơn (300 dpi là đủ)."
        )
    largest = math.sqrt(material_images.MAX_PIXELS / (page.rect.width * page.rect.height))
    zoom = min(zoom, largest)
    fitz.TOOLS.reset_mupdf_warnings()
    pixmap = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    # Thiếu RAM để giải mã một hình thì MuPDF bỏ hình đó và chỉ ghi cảnh báo. Trang thiếu hình mà
    # vẫn đem OCR thì mất chữ mà không ai biết.
    if "alloc" in fitz.TOOLS.mupdf_warnings():
        raise MemoryError
    return pixmap


def _image_png(doc: fitz.Document, xref: int, smask: int) -> tuple[bytes, bytes | None] | None:
    try:
        pix = fitz.Pixmap(doc, xref)
        if pix.colorspace is None:  # mặt nạ tô màu, không phải hình
            return None
        if pix.alpha:
            pix = fitz.Pixmap(pix, 0)
        if pix.colorspace.n != 3:
            pix = fitz.Pixmap(fitz.csRGB, pix)
        mask = fitz.Pixmap(doc, smask).tobytes("png") if smask else None
        return pix.tobytes("png"), mask
    except Exception:
        return None


def _pdf_raw_images(content: bytes, first: int, last: int) -> list[RawImage]:
    raws: list[RawImage] = []
    with _reading("PDF"), _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc:
        # Đếm trên cả tài liệu, để đọc từng khoảng trang vẫn nhận ra logo.
        pages_of = Counter(
            xref for page in doc for xref in {item[0] for item in _drawn_images(page)}
        )
        decoded: dict[int, tuple[bytes, bytes | None] | None] = {}
        for number in range(first, last + 1):
            page = doc.load_page(number - 1)
            items = _drawn_images(page)
            # get_image_rects giải nén mọi ảnh của trang, nên chặn ảnh quá lớn trước đó. Nó giải
            # nén cả ảnh có độ đục 0 mà get_image_info bỏ qua, nên phải xét thêm item[0].
            xrefs = [xref for item in items for xref in item[:2]]
            if not items or _largest_image(page, xrefs) > material_images.MAX_PIXELS:
                continue
            placed = [(rect, item) for item in items for rect in page.get_image_rects(item[0])]
            visible = page.rect * page.derotation_matrix
            covered = sum(abs(rect & visible) for rect, _ in placed)
            text = (page.get_text("text") or "").strip()
            if _too_little_text(text) and covered > SCAN_COVERAGE * abs(visible):
                continue  # trang scan: hình chính là trang sách
            blocks = [block for block in page.get_text("blocks") if block[6] == 0]
            for rect, item in sorted(placed, key=lambda p: (p[0].y0, p[0].x0)):
                xref, smask = item[0], item[1]
                if pages_of[xref] >= material_images.LOGO_PAGES:
                    continue
                # Ảnh phủ kín trang là bản scan đã có sẵn lớp chữ, hoặc ảnh nền.
                if abs(rect & visible) > SCAN_COVERAGE * abs(visible):
                    continue
                if xref not in decoded:
                    decoded[xref] = _image_png(doc, xref, smask)
                if decoded[xref] is None:
                    continue
                offset = text_length(f"## Page {number}")
                offset += sum(text_length(b[4]) for b in blocks if b[1] < rect.y0)
                data, mask = decoded[xref]
                raws.append(RawImage(data, number, offset, mask))
    return raws


def _read_pdf_images(content: bytes, first: int, last: int) -> list[ExtractedImage]:
    # Pillow chạy sau khi đã nhả khóa PyMuPDF.
    return select_images(_pdf_raw_images(content, first, last))


def _cut_pdf(content: bytes, first: int, last: int) -> bytes:
    with _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc, fitz.open() as part:
        part.insert_pdf(doc, from_page=first - 1, to_page=last - 1)
        return part.tobytes()


def _draw_for_ocr(page: fitz.Page, image_limit: int) -> bytes:
    """Ảnh gửi OCR: ảnh JPEG gốc nếu PDF do images_to_pdf ghép, còn lại vẽ trang thành PNG."""
    images = page.get_images()
    if page.parent.metadata.get("subject") == _PHOTO_SET and len(images) == 1:
        photo = page.parent.extract_image(images[0][0])
        if photo and photo["ext"] == "jpeg":
            return photo["image"]
    return _draw_page(page, 150 / 72, image_limit).tobytes("png")


def pages_to_ocr(content: bytes, pages: Iterable[int]) -> list[int]:
    """Những trang trong `pages` sẽ phải gửi OCR, theo đúng cách chọn của _scan_pdf.

    Chỉ đọc lớp chữ, không vẽ trang nào, nên đủ nhanh để gọi ngay trong request.
    """
    found: list[int] = []
    with _reading("PDF"), _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc:
        for number in pages:
            page = doc.load_page(number - 1)
            text = (page.get_text("text") or "").strip()
            if _too_little_text(text) or (
                not settings.OCR_MOCK_MODE and _needs_vision_ocr(page, text)
            ):
                found.append(number)
    return found


def _scan_pdf(content: bytes, first: int, last: int) -> list[tuple[int, str, bytes | None]]:
    """Mỗi trang: (số trang, lớp chữ, ảnh PNG nếu phải OCR).

    Trang scan luôn được OCR. Trang đã đủ chữ chỉ dùng phần còn lại của OCR_MAX_PAGES.
    """
    pages: list[tuple[int, str, bytes | None]] = []
    with _reading("PDF"), _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc:
        image_limit = _page_image_limit(doc)
        texts = {
            number: (doc.load_page(number - 1).get_text("text") or "").strip()
            for number in range(first, last + 1)
        }
        optional_left = settings.OCR_MAX_PAGES - sum(map(_too_little_text, texts.values()))
        if settings.OCR_MOCK_MODE:
            optional_left = 0  # OCR giả sẽ thay mất chữ thật
        for number, text in texts.items():
            page = doc.load_page(number - 1)
            image = None
            if _too_little_text(text):
                image = _draw_for_ocr(page, image_limit)
            elif optional_left > 0 and _needs_vision_ocr(page, text):
                try:
                    image = _draw_for_ocr(page, image_limit)
                    optional_left -= 1
                except Exception:
                    logger.warning("Không vẽ được trang %s, giữ lớp chữ", number, exc_info=True)
            pages.append((number, text, image))
    return pages


async def _gather_or_stop[T](jobs: Iterable[Coroutine[Any, Any, T]]) -> list[T]:
    """Như asyncio.gather, nhưng một trang lỗi thì hủy các trang còn lại, khỏi tốn tiền thêm."""
    try:
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(job) for job in jobs]
    except ExceptionGroup as errors:
        raise errors.exceptions[0] from errors
    return [task.result() for task in tasks]


class DocumentProcessor:
    def __init__(
        self,
        ocr_service: OCRService | None = None,
        *,
        optional_ocr_timeout: float | None = None,
    ) -> None:
        self.ocr = ocr_service or OCRService()
        self.optional_ocr_timeout = optional_ocr_timeout or OPTIONAL_OCR_TIMEOUT_SEC

    async def process(
        self,
        *,
        filename: str,
        content: bytes,
        content_type: str = "",
        page_range: tuple[int, int] | None = None,
    ) -> ProcessedMaterial:
        """`page_range` (tính cả hai đầu) chỉ áp dụng cho file có trang."""
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Unsupported file format '{ext}'. "
                    f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
                ),
            )

        if ext in TEXT_EXTENSIONS:
            return self._unpaged_result(content.decode("utf-8", errors="replace"))

        if ext in IMAGE_EXTENSIONS:
            with _reading_photo("Ảnh"):
                open_photo(content)
            mime = content_type if content_type.startswith("image/") else f"image/{ext.lstrip('.')}"
            ocr_md = await self.ocr.extract_markdown_from_image(
                image_bytes=content,
                mime_type=mime,
                page_label=filename,
            )
            return self._paged_result([(1, ocr_md)], page_count=1, ocr_used=True)

        if ext == ".docx":
            text, images = await isolated.run(_read_docx, content)
            return replace(self._unpaged_result(text), images=images)

        if ext == ".pptx":
            slides, images = await isolated.run(_read_pptx, content, page_range)
            first, last = page_range or (1, len(slides))
            result = self._paged_result(
                list(enumerate(slides, start=1))[first - 1 : last],
                page_count=len(slides),
                ocr_used=False,
                label="Slide",
            )
            return replace(result, images=images)

        total = await isolated.run(pdf_page_count, content)
        if page_range is None and total > settings.OCR_MAX_PAGES:
            return ProcessedMaterial(
                text="",
                page_count=total,
                ocr_used=False,
                sections=[],
                needs_page_range=True,
            )
        first, last = page_range or (1, total)
        images = await isolated.run(_read_pdf_images, content, first, last)
        if settings.PARSER_BACKEND in {"docling_http", "mineru_http"} and settings.PARSER_SERVICE_URL:
            if (first, last) != (1, total):
                content = await isolated.run(_cut_pdf, content, first, last)
            result = await self._parse_pdf_via_sidecar(
                filename=filename, content=content, first=first, last=last, total=total
            )
        else:
            result = await self._parse_pdf_hybrid(content, first=first, last=last, total=total)
        return replace(result, images=images)

    async def process_images(self, images: list[bytes]) -> ProcessedMaterial:
        """OCR bộ ảnh JPEG chụp trang sách; kết quả giữ đúng thứ tự ảnh."""
        limit = asyncio.Semaphore(OCR_CONCURRENCY)

        async def read(number: int, image: bytes) -> tuple[int, str]:
            async with limit:
                markdown = await self.ocr.extract_markdown_from_image(
                    image_bytes=image, mime_type="image/jpeg", page_label=f"Page {number}"
                )
            return number, markdown

        pages = await _gather_or_stop(read(n, image) for n, image in enumerate(images, start=1))
        return self._paged_result(pages, page_count=len(images), ocr_used=True)

    async def _parse_pdf_via_sidecar(
        self, *, filename: str, content: bytes, first: int, last: int, total: int
    ) -> ProcessedMaterial:
        url = settings.PARSER_SERVICE_URL.rstrip("/")
        async with httpx.AsyncClient(timeout=300.0) as client:
            files = {"file": (filename, content, "application/pdf")}
            resp = await client.post(f"{url}/convert", files=files)
            resp.raise_for_status()
            data = resp.json()
        markdown = self._clean_text(str(data.get("markdown") or data.get("text") or ""))
        if len(markdown) > MAX_TEXT_CHARS:
            raise too_long()
        # Sidecar không cho biết chữ thuộc trang nào, nên mỗi mục mang cả khoảng đã gửi.
        sections = self._page_sections(markdown, first, last, "Page")
        return ProcessedMaterial(
            text=markdown,
            page_count=total,
            ocr_used=bool(data.get("ocr_used", True)),
            sections=sections,
            pages_read=[{"page_start": first, "page_end": last}],
        )

    async def _parse_pdf_hybrid(
        self, content: bytes, *, first: int, last: int, total: int
    ) -> ProcessedMaterial:
        """Đọc lớp chữ trên CPU, chỉ gọi OCR cho trang scan, vỡ font hoặc bị trộn hai cột."""
        scanned = await isolated.run(_scan_pdf, content, first, last)
        markdowns = {number: f"## Page {number}\n\n{text}" for number, text, _ in scanned}
        limit = asyncio.Semaphore(OCR_CONCURRENCY)

        async def read(number: int, image: bytes) -> str:
            mime = "image/jpeg" if image.startswith(b"\xff\xd8") else "image/png"
            return await self.ocr.extract_markdown_from_image(
                image_bytes=image, mime_type=mime, page_label=f"Page {number}"
            )

        async def read_scan(number: int, image: bytes) -> None:
            async with limit:
                markdowns[number] = await read(number, image)

        # Trang scan đọc trước: lỗi thì cả lần đọc lỗi, khỏi tốn tiền cho trang đã đủ chữ.
        to_ocr = [page for page in scanned if page[2] is not None]
        scans = [(number, image) for number, text, image in to_ocr if _too_little_text(text)]
        optional = [page for page in to_ocr if not _too_little_text(page[1])]
        await _gather_or_stop(read_scan(*page) for page in scans)
        ocr_used = bool(scans)
        ocr_failed = False

        async def improve(number: int, text: str, image: bytes) -> None:
            """Trang đã đủ chữ: OCR lỗi, quá chậm hoặc đọc sót thì giữ lớp chữ."""
            nonlocal ocr_failed, ocr_used
            async with limit:
                if ocr_failed:  # tránh chờ hết hạn từng trang
                    return
                try:
                    async with asyncio.timeout(self.optional_ocr_timeout):
                        markdown = await read(number, image)
                except Exception:
                    logger.warning("OCR lỗi ở trang %s, giữ lớp chữ", number, exc_info=True)
                    ocr_failed = True
                    return
            if not _ocr_lost_text(text, markdown):
                markdowns[number] = markdown
                ocr_used = True

        await asyncio.gather(*(improve(*page) for page in optional))
        return self._paged_result(list(markdowns.items()), page_count=total, ocr_used=ocr_used)

    def _unpaged_result(self, raw_text: str) -> ProcessedMaterial:
        cleaned = self._clean_text(raw_text)
        if len(cleaned) > MAX_TEXT_CHARS:  # chặn trước khi chia mục
            raise too_long()
        sections = self._split_sections(cleaned)
        for section in sections:
            section.update(page_start=None, page_end=None)
        return ProcessedMaterial(text=cleaned, page_count=1, ocr_used=False, sections=sections)

    def _page_sections(
        self, markdown: str, first: int, last: int, label: str
    ) -> list[dict[str, Any]]:
        sections = self._split_sections(markdown)
        for section in sections:
            section.update(page_start=first, page_end=last, page_label=f"{label} {first}")
            # "Section N" đánh lại từ 1 ở mỗi trang nên vô nghĩa, dùng số trang thay thế.
            if not section["content"].startswith("#"):
                section["heading"] = f"{label} {first}"
        return sections

    def _paged_result(
        self,
        pages: list[tuple[int, str]],
        *,
        page_count: int,
        ocr_used: bool,
        label: str = "Page",
    ) -> ProcessedMaterial:
        """Tách mục theo từng trang để số trang của mỗi mục chính xác."""
        if sum(len(markdown) for _, markdown in pages) > MAX_TEXT_CHARS:
            raise too_long()
        texts: list[str] = []
        sections: list[dict[str, Any]] = []
        for number, markdown in pages:
            cleaned = self._clean_text(markdown)
            texts.append(cleaned)
            sections.extend(self._page_sections(cleaned, number, number, label))
        inherit_headings(sections)
        for index, section in enumerate(sections, start=1):
            section["index"] = index
        return ProcessedMaterial(
            text="\n\n".join(text for text in texts if text),
            page_count=page_count,
            ocr_used=ocr_used,
            sections=sections,
            pages_read=to_ranges({number for number, _ in pages}),
        )

    @staticmethod
    def _extract_docx(doc: DocxDocument) -> str:
        blocks = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            rows = [
                "| " + " | ".join(c.text.strip().replace("\n", " ") for c in row.cells) + " |"
                for row in table.rows
            ]
            if rows:
                blocks.append("\n".join(rows))
        return "\n\n".join(blocks)

    @staticmethod
    def _extract_pptx(prs: PptxPresentation) -> list[str]:
        slides_text: list[str] = []
        for idx, slide in enumerate(prs.slides, start=1):
            parts: list[str] = [f"## Slide {idx}"]
            for shape in slide.shapes:
                if shape.has_text_frame and shape.text_frame.text.strip():
                    parts.append(shape.text_frame.text.strip())
                if shape.has_table:
                    for row in shape.table.rows:
                        cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                        parts.append("| " + " | ".join(cells) + " |")
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text.strip()
                if notes:
                    parts.append(f"Notes: {notes}")
            slides_text.append("\n".join(parts))
        return slides_text

    @staticmethod
    def _clean_text(text: str) -> str:
        # \v và \f là ngắt dòng của PowerPoint/PDF; NUL làm Postgres từ chối cả dòng.
        normalized = text.replace("\r\n", "\n")
        normalized = re.sub(r"[\r\x0b\x0c]", "\n", normalized)
        normalized = _CONTROL_CHARS.sub("", normalized)
        return re.sub(r"\n{3,}", "\n\n", normalized).strip()

    @staticmethod
    def _split_long(text: str, max_chars: int) -> list[str]:
        """Cắt ở chỗ tự nhiên nhất còn lại: dòng trống, xuống dòng, câu, từ, rồi cắt cứng."""
        chunks: list[str] = []
        while len(text) > max_chars:
            cut = max_chars
            for pattern in _CUT_POINTS:
                # Chỗ cắt quá sớm sẽ để lại mẩu vụn, ví dụ chỉ mỗi dòng tiêu đề.
                ends = [m.end() for m in pattern.finditer(text, max_chars // 4, max_chars)]
                if ends:
                    cut = ends[-1]
                    break
            chunks.append(text[:cut].rstrip())
            text = text[cut:].lstrip()
        return [*chunks, text] if text else chunks

    @staticmethod
    def _split_sections(text: str, max_chars: int = SECTION_CHARS) -> list[dict[str, Any]]:
        if not text:
            return []

        sections: list[dict[str, Any]] = []
        for part in re.split(r"(?m)^(?=#{1,3}\s+)", text):
            part = part.strip()
            if not part:
                continue
            first_line = part.splitlines()[0]
            heading = (
                first_line.lstrip("#").strip()
                if first_line.startswith("#")
                else f"Section {len(sections) + 1}"
            )
            for chunk in DocumentProcessor._split_long(part, max_chars):
                sections.append(
                    {
                        "index": len(sections) + 1,
                        "heading": heading[:140],
                        "content": chunk,
                        "char_count": len(chunk),
                    }
                )
        return sections
