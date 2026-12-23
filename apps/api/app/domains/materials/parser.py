import asyncio
import io
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
import httpx
from docx import Document
from fastapi import HTTPException, status
from PIL import Image, ImageOps
from pptx import Presentation

from app.core.config import settings
from app.domains.materials.ocr import OCRService

TEXT_EXTENSIONS = {".txt", ".md"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
OFFICE_EXTENSIONS = {".docx", ".pptx"}
PDF_EXTENSIONS = {".pdf"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | IMAGE_EXTENSIONS | OFFICE_EXTENSIONS | PDF_EXTENSIONS
PAGED_EXTENSIONS = IMAGE_EXTENSIONS | PDF_EXTENSIONS | {".pptx"}

PREVIEW_WIDTH = 480
OCR_CONCURRENCY = 3
# Tiêu đề do máy tự đặt, không phải tiêu đề thật của tài liệu.
_AUTO_HEADING = re.compile(r"(?:Page|Slide|Trang|Section)\s+\d+(?:\s*\(.*\))?", re.IGNORECASE)
# PyMuPDF không an toàn khi nhiều luồng cùng gọi.
_FITZ_LOCK = threading.Lock()


# TODO(PR-PIPE-10): Trả thêm danh sách hình lấy được từ tài liệu (kèm trang và mục gần nhất).
@dataclass
class ProcessedMaterial:
    text: str
    page_count: int
    ocr_used: bool
    sections: list[dict[str, Any]]
    pages_read: list[dict[str, int]] = field(default_factory=list)
    # PDF dài hơn giới hạn và chưa chọn trang: chưa đọc chữ nào.
    needs_page_range: bool = False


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


def _load_upright(content: bytes) -> Image.Image:
    """Mở ảnh, xoay theo EXIF (ảnh điện thoại) và đổ nền trắng cho vùng trong suốt."""
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(content))).convert("RGBA")
    background = Image.new("RGBA", image.size, "white")
    background.alpha_composite(image)
    return background.convert("RGB")


def _to_jpeg(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    return buffer.getvalue()


def images_to_pdf(images: list[bytes]) -> tuple[bytes, list[bytes]]:
    """Ghép ảnh thành một PDF (mỗi ảnh một trang); trả kèm ảnh JPEG đã chuẩn hóa để OCR."""
    jpegs: list[bytes] = []
    sizes: list[tuple[int, int]] = []
    for number, content in enumerate(images, start=1):
        try:
            image = _load_upright(content)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Ảnh thứ {number} bị hỏng, không mở được. Vui lòng chụp hoặc chọn lại.",
            ) from exc
        jpegs.append(_to_jpeg(image))
        sizes.append(image.size)

    with _FITZ_LOCK:
        doc = fitz.open()
        for jpeg, (width, height) in zip(jpegs, sizes, strict=True):
            page = doc.new_page(width=width, height=height)
            page.insert_image(page.rect, stream=jpeg)
        pdf = doc.tobytes()
        doc.close()
    return pdf, jpegs


def render_preview(*, filename: str, content: bytes, page: int) -> bytes:
    """Ảnh JPEG nhỏ của một trang PDF hoặc của ảnh đơn. Trang phải nằm trong file."""
    if Path(filename).suffix.lower() in IMAGE_EXTENSIONS:
        image = _load_upright(content)
        image.thumbnail((PREVIEW_WIDTH, PREVIEW_WIDTH * 3))
        return _to_jpeg(image)
    with _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc:
        pdf_page = doc.load_page(page - 1)
        zoom = PREVIEW_WIDTH / pdf_page.rect.width
        return pdf_page.get_pixmap(matrix=fitz.Matrix(zoom, zoom)).tobytes("jpeg")


def _pdf_page_count(content: bytes) -> int:
    with _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc:
        return len(doc)


def _cut_pdf(content: bytes, first: int, last: int) -> bytes:
    with _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc, fitz.open() as part:
        part.insert_pdf(doc, from_page=first - 1, to_page=last - 1)
        return part.tobytes()


def _scan_pdf(content: bytes, first: int, last: int) -> list[tuple[int, str, bytes | None]]:
    """Mỗi trang: (số trang, lớp chữ, ảnh PNG nếu quá ít chữ và phải OCR)."""
    pages: list[tuple[int, str, bytes | None]] = []
    with _FITZ_LOCK, fitz.open(stream=content, filetype="pdf") as doc:
        for number in range(first, last + 1):
            page = doc.load_page(number - 1)
            text = (page.get_text("text") or "").strip()
            image = None
            # TODO(PR-PIPE-01): Thay điều kiện này bằng _needs_vision_ocr(page, text): ít chữ,
            # vỡ font (ký tự U+FFFD) hoặc 2 cột thì cũng gửi OCR, không vượt OCR_MAX_PAGES.
            if len(text) < settings.OCR_MIN_CHARS_PER_PAGE:
                image = page.get_pixmap(dpi=150).tobytes("png")
            pages.append((number, text, image))
    return pages


class DocumentProcessor:
    def __init__(self, ocr_service: OCRService | None = None) -> None:
        self.ocr = ocr_service or OCRService()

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
            mime = content_type if content_type.startswith("image/") else f"image/{ext.lstrip('.')}"
            ocr_md = await self.ocr.extract_markdown_from_image(
                image_bytes=content,
                mime_type=mime,
                page_label=filename,
            )
            return self._paged_result([(1, ocr_md)], page_count=1, ocr_used=True)

        # TODO(PR-PIPE-10): File DOCX/PPTX/PDF hỏng phải trả 422 kèm lý do rõ, không để 500.
        # Lấy cả hình trong DOCX, PPTX, PDF; bỏ logo, hình lặp và hình quá nhỏ.
        if ext == ".docx":
            return self._unpaged_result(self._extract_docx(content))

        if ext == ".pptx":
            slides = self._extract_pptx(content)
            first, last = page_range or (1, len(slides))
            return self._paged_result(
                list(enumerate(slides, start=1))[first - 1 : last],
                page_count=max(1, len(slides)),
                ocr_used=False,
                label="Slide",
            )

        total = await asyncio.to_thread(_pdf_page_count, content)
        if page_range is None and total > settings.OCR_MAX_PAGES:
            return ProcessedMaterial(
                text="",
                page_count=total,
                ocr_used=False,
                sections=[],
                needs_page_range=True,
            )
        first, last = page_range or (1, total)
        if settings.PARSER_BACKEND in {"docling_http", "mineru_http"} and settings.PARSER_SERVICE_URL:
            if (first, last) != (1, total):
                content = await asyncio.to_thread(_cut_pdf, content, first, last)
            return await self._parse_pdf_via_sidecar(
                filename=filename, content=content, first=first, last=last, total=total
            )
        return await self._parse_pdf_hybrid(content, first=first, last=last, total=total)

    async def process_images(self, images: list[bytes]) -> ProcessedMaterial:
        """OCR bộ ảnh JPEG chụp trang sách; kết quả giữ đúng thứ tự ảnh."""
        limit = asyncio.Semaphore(OCR_CONCURRENCY)

        async def read(number: int, image: bytes) -> tuple[int, str]:
            async with limit:
                markdown = await self.ocr.extract_markdown_from_image(
                    image_bytes=image, mime_type="image/jpeg", page_label=f"Page {number}"
                )
            return number, markdown

        pages = await asyncio.gather(*(read(n, image) for n, image in enumerate(images, start=1)))
        return self._paged_result(list(pages), page_count=len(images), ocr_used=True)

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
        """Reads digital PDF pages on CPU and only invokes OCR on low-density scanned pages."""
        pages: list[tuple[int, str]] = []
        ocr_used = False
        for number, text, image in await asyncio.to_thread(_scan_pdf, content, first, last):
            if image is None:
                pages.append((number, f"## Page {number}\n\n{text}"))
                continue
            ocr_used = True
            ocr_md = await self.ocr.extract_markdown_from_image(
                image_bytes=image,
                mime_type="image/png",
                page_label=f"Page {number}",
            )
            pages.append((number, ocr_md))
        return self._paged_result(pages, page_count=total, ocr_used=ocr_used)

    def _unpaged_result(self, raw_text: str) -> ProcessedMaterial:
        cleaned = self._clean_text(raw_text)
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
    def _extract_docx(content: bytes) -> str:
        doc = Document(io.BytesIO(content))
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
    def _extract_pptx(content: bytes) -> list[str]:
        prs = Presentation(io.BytesIO(content))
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
    # TODO(PR-PIPE-10): Loại ký tự NUL khỏi văn bản.
    def _clean_text(text: str) -> str:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        return re.sub(r"\n{3,}", "\n\n", normalized).strip()

    @staticmethod
    # TODO(PR-PIPE-10): Mục dài hơn max_chars phải được chia nhỏ kể cả khi không có dòng trống.
    def _split_sections(text: str, max_chars: int = 3000) -> list[dict[str, Any]]:
        if not text:
            return []

        raw_parts = re.split(r"(?m)^(?=#{1,3}\s+)", text)
        sections: list[dict[str, Any]] = []
        idx = 1

        for part in raw_parts:
            part = part.strip()
            if not part:
                continue
            lines = part.splitlines()
            heading = lines[0].lstrip("#").strip() if lines[0].startswith("#") else f"Section {idx}"

            if len(part) <= max_chars:
                sections.append(
                    {"index": idx, "heading": heading[:140], "content": part, "char_count": len(part)}
                )
                idx += 1
                continue

            buf: list[str] = []
            buf_len = 0
            for para in part.split("\n\n"):
                if buf_len + len(para) > max_chars and buf:
                    chunk_str = "\n\n".join(buf)
                    sections.append(
                        {
                            "index": idx,
                            "heading": heading[:140],
                            "content": chunk_str,
                            "char_count": len(chunk_str),
                        }
                    )
                    idx += 1
                    buf = [para]
                    buf_len = len(para)
                else:
                    buf.append(para)
                    buf_len += len(para) + 2
            if buf:
                chunk_str = "\n\n".join(buf)
                sections.append(
                    {
                        "index": idx,
                        "heading": heading[:140],
                        "content": chunk_str,
                        "char_count": len(chunk_str),
                    }
                )
                idx += 1

        return sections
