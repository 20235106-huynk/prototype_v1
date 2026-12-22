import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
import httpx
from docx import Document
from fastapi import HTTPException, status
from pptx import Presentation

from app.core.config import settings
from app.domains.materials.ocr import OCRService

TEXT_EXTENSIONS = {".txt", ".md"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
OFFICE_EXTENSIONS = {".docx", ".pptx"}
PDF_EXTENSIONS = {".pdf"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | IMAGE_EXTENSIONS | OFFICE_EXTENSIONS | PDF_EXTENSIONS


# TODO(PR-PIPE-10): Trả thêm danh sách hình lấy được từ tài liệu (kèm trang và mục gần nhất).
@dataclass
class ProcessedMaterial:
    text: str
    page_count: int
    ocr_used: bool
    sections: list[dict[str, Any]]


class DocumentProcessor:
    def __init__(self, ocr_service: OCRService | None = None) -> None:
        self.ocr = ocr_service or OCRService()

    async def process(
        self, *, filename: str, content: bytes, content_type: str = ""
    ) -> ProcessedMaterial:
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
            cleaned = self._clean_text(content.decode("utf-8", errors="replace"))
            return ProcessedMaterial(
                text=cleaned,
                page_count=1,
                ocr_used=False,
                sections=self._split_sections(cleaned),
            )

        if ext in IMAGE_EXTENSIONS:
            mime = content_type if content_type.startswith("image/") else f"image/{ext.lstrip('.')}"
            ocr_md = await self.ocr.extract_markdown_from_image(
                image_bytes=content,
                mime_type=mime,
                page_label=filename,
            )
            cleaned = self._clean_text(ocr_md)
            return ProcessedMaterial(
                text=cleaned,
                page_count=1,
                ocr_used=True,
                sections=self._split_sections(cleaned),
            )

        # TODO(PR-PIPE-10): File DOCX/PPTX/PDF hỏng phải trả 422 kèm lý do rõ, không để 500.
        # Lấy cả hình trong DOCX, PPTX, PDF; bỏ logo, hình lặp và hình quá nhỏ.
        if ext == ".docx":
            cleaned = self._clean_text(self._extract_docx(content))
            return ProcessedMaterial(
                text=cleaned,
                page_count=1,
                ocr_used=False,
                sections=self._split_sections(cleaned),
            )

        if ext == ".pptx":
            raw_text, slide_count = self._extract_pptx(content)
            cleaned = self._clean_text(raw_text)
            return ProcessedMaterial(
                text=cleaned,
                page_count=slide_count,
                ocr_used=False,
                sections=self._split_sections(cleaned),
            )

        if settings.PARSER_BACKEND in {"docling_http", "mineru_http"} and settings.PARSER_SERVICE_URL:
            return await self._parse_pdf_via_sidecar(filename=filename, content=content)
        return await self._parse_pdf_hybrid(content)

    async def _parse_pdf_via_sidecar(
        self, *, filename: str, content: bytes
    ) -> ProcessedMaterial:
        url = settings.PARSER_SERVICE_URL.rstrip("/")
        async with httpx.AsyncClient(timeout=300.0) as client:
            files = {"file": (filename, content, "application/pdf")}
            resp = await client.post(f"{url}/convert", files=files)
            resp.raise_for_status()
            data = resp.json()
            markdown = self._clean_text(str(data.get("markdown") or data.get("text") or ""))
            return ProcessedMaterial(
                text=markdown,
                page_count=int(data.get("page_count") or 1),
                ocr_used=bool(data.get("ocr_used", True)),
                sections=self._split_sections(markdown),
            )

    # TODO(PR-FLOW-10): Đọc khoảng trang giáo viên chọn thay vì luôn đọc các trang đầu.
    # Giới hạn OCR_MAX_PAGES tính trên khoảng đó; bỏ qua trang đã có trong pages_read.
    async def _parse_pdf_hybrid(self, content: bytes) -> ProcessedMaterial:
        """Reads digital PDF pages on CPU and only invokes OCR on low-density scanned pages."""
        doc = fitz.open(stream=content, filetype="pdf")
        try:
            total_pages = len(doc)
            limit = min(total_pages, settings.OCR_MAX_PAGES)
            page_outputs: list[str] = []
            ocr_used = False

            for idx in range(limit):
                page = doc.load_page(idx)
                native_text = (page.get_text("text") or "").strip()

                # TODO(PR-PIPE-01): Thay điều kiện này bằng _needs_vision_ocr(page, text): ít chữ,
                # vỡ font (ký tự U+FFFD) hoặc 2 cột thì cũng gửi OCR, không vượt OCR_MAX_PAGES.
                if len(native_text) >= settings.OCR_MIN_CHARS_PER_PAGE:
                    page_outputs.append(f"## Page {idx + 1}\n\n{native_text}")
                else:
                    ocr_used = True
                    pix = page.get_pixmap(dpi=150)
                    ocr_md = await self.ocr.extract_markdown_from_image(
                        image_bytes=pix.tobytes("png"),
                        mime_type="image/png",
                        page_label=f"Page {idx + 1}",
                    )
                    page_outputs.append(ocr_md or f"## Page {idx + 1}\n\n(No text detected)")

            combined = self._clean_text("\n\n".join(page_outputs))
            return ProcessedMaterial(
                text=combined,
                page_count=total_pages,
                ocr_used=ocr_used,
                sections=self._split_sections(combined),
            )
        finally:
            doc.close()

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
    def _extract_pptx(content: bytes) -> tuple[str, int]:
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
        return "\n\n".join(slides_text), max(1, len(prs.slides))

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
