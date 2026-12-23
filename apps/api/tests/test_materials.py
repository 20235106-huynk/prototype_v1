"""Test upload học liệu và chia mục sec_XX."""

# TODO(PR-PIPE-02): PDF scan nhiều trang đi từ processing sang ready sau khi worker chạy xong.

import uuid

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.materials import router as materials_router
from app.domains.materials.models import MaterialSection
from tests.sample_files import (
    DOCX_TYPE,
    PPTX_TYPE,
    make_docx,
    make_image,
    make_pdf,
    make_pptx,
)

UPLOAD = "/api/v1/materials/upload"
LONG_LINE = "Newton's second law links net force, mass and acceleration of a body. "


async def _upload(
    client: httpx.AsyncClient, headers: dict[str, str], name: str, data: bytes, mime: str
) -> httpx.Response:
    return await client.post(UPLOAD, headers=headers, files={"file": (name, data, mime)})


async def _sections(db: AsyncSession, material_id: str) -> list[MaterialSection]:
    result = await db.scalars(
        select(MaterialSection)
        .where(MaterialSection.material_id == uuid.UUID(material_id))
        .order_by(MaterialSection.section_index)
    )
    return list(result)


async def test_markdown_is_split_by_heading(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    text = "# Lực\n\nLực gây ra gia tốc.\n\n## Khối lượng\n\nĐo mức quán tính.\n"
    response = await _upload(client, user_headers, "bai.md", text.encode(), "text/markdown")

    assert response.status_code == 201
    body = response.json()
    assert (body["ocr_used"], body["page_count"], body["section_count"]) == (False, 1, 2)
    sections = await _sections(db_session, body["id"])
    assert [(s.section_code, s.heading) for s in sections] == [
        ("sec_01", "Lực"),
        ("sec_02", "Khối lượng"),
    ]
    assert "Lực gây ra gia tốc." in sections[0].content


async def test_docx_keeps_paragraphs_and_tables(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    data = make_docx(["Định luật II Newton"], table=[["Đại lượng", "Đơn vị"], ["Lực", "N"]])
    response = await _upload(client, user_headers, "bai.docx", data, DOCX_TYPE)

    assert response.status_code == 201
    assert response.json()["ocr_used"] is False
    [section] = await _sections(db_session, response.json()["id"])
    assert "Định luật II Newton" in section.content
    assert "| Lực | N |" in section.content


async def test_pptx_reads_slides_and_notes_in_order(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    data = make_pptx([("Mở đầu", "Hỏi bài cũ"), ("Luyện tập", "Chia nhóm")])
    response = await _upload(client, user_headers, "bai.pptx", data, PPTX_TYPE)

    assert response.status_code == 201
    assert response.json()["page_count"] == 2
    sections = await _sections(db_session, response.json()["id"])
    assert [(s.section_code, s.page_label) for s in sections] == [
        ("sec_01", "Slide 1"),
        ("sec_02", "Slide 2"),
    ]
    assert "Mở đầu" in sections[0].content and "Notes: Hỏi bài cũ" in sections[0].content
    assert "Luyện tập" in sections[1].content


async def test_pdf_with_text_layer_skips_ocr(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    data = make_pdf([LONG_LINE + "Page one.", LONG_LINE + "Page two."])
    response = await _upload(client, user_headers, "bai.pdf", data, "application/pdf")

    assert response.status_code == 201
    body = response.json()
    assert (body["ocr_used"], body["page_count"]) == (False, 2)
    sections = await _sections(db_session, body["id"])
    assert [(s.section_code, s.page_label) for s in sections] == [
        ("sec_01", "Page 1"),
        ("sec_02", "Page 2"),
    ]
    assert "Page two." in sections[1].content


async def test_scanned_pdf_page_goes_to_ocr(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    data = make_pdf([LONG_LINE, ""])
    response = await _upload(client, user_headers, "scan.pdf", data, "application/pdf")

    assert response.status_code == 201
    assert response.json()["ocr_used"] is True
    sections = await _sections(db_session, response.json()["id"])
    assert "OCR Mock" not in sections[0].content
    assert "OCR Mock" in sections[1].content


async def test_photo_goes_to_ocr(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    response = await _upload(client, user_headers, "trang.png", make_image(), "image/png")

    assert response.status_code == 201
    assert response.json()["ocr_used"] is True
    assert [s.section_code for s in await _sections(db_session, response.json()["id"])] == [
        "sec_01"
    ]


@pytest.mark.parametrize(
    ("name", "data", "expected"),
    [
        ("virus.exe", b"MZ\x90", 400),
        ("rong.txt", b"", 400),
        ("khong-chu.txt", b"   \n\n ", 422),
        ("khong-chu.docx", make_docx([]), 422),
    ],
)
async def test_unusable_files_are_rejected(
    client: httpx.AsyncClient, user_headers: dict[str, str], name: str, data: bytes, expected: int
):
    response = await _upload(client, user_headers, name, data, "application/octet-stream")

    assert response.status_code == expected
    assert (await client.get("/api/v1/materials", headers=user_headers)).json() == []


async def test_file_over_limit_is_rejected(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    assert materials_router.MAX_UPLOAD_BYTES == 25 * 1024 * 1024
    data = b"a" * (materials_router.MAX_UPLOAD_BYTES + 1)
    response = await _upload(client, user_headers, "lon.txt", data, "text/plain")
    assert response.status_code == 413


async def test_materials_are_private(
    client: httpx.AsyncClient, user_headers: dict[str, str], admin_headers: dict[str, str]
):
    await _upload(client, user_headers, "bai.md", b"# A\n\nNoi dung", "text/markdown")

    assert len((await client.get("/api/v1/materials", headers=user_headers)).json()) == 1
    assert (await client.get("/api/v1/materials", headers=admin_headers)).json() == []
