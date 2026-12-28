"""Test lấy hình gốc từ tài liệu, chặn file hỏng và chia mục quá dài (PR-PIPE-10)."""

import asyncio
import io
import uuid
from typing import Any

import fitz
import httpx
import pytest
from docx import Document
from PIL import EpsImagePlugin, Image, ImageDraw
from pptx import Presentation
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.storage import get_private_storage
from app.domains.auth.models import User
from app.domains.materials import images as material_images
from app.domains.materials import router as materials_router
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import LearningMaterial, MaterialImage, MaterialSection
from app.domains.materials.parser import DocumentProcessor
from app.domains.materials.schemas import ReadPagesRequest
from tests.conftest import signed_key
from tests.sample_files import DOCX_TYPE, PPTX_TYPE, make_docx, make_pdf, make_pptx

MATERIALS = "/api/v1/materials"
LINE = "Newton's second law links net force, mass and acceleration of a body. "


def _picture(seed: int, size: tuple[int, int] = (400, 300), image_format: str = "PNG") -> bytes:
    """Hình hai màu, mỗi seed một nội dung khác nhau."""
    image = Image.new("RGB", size, "white")
    box = (10, 10, size[0] // 2 + seed, size[1] // 2 + seed)
    ImageDraw.Draw(image).rectangle(box, fill=(200, seed % 250, 40))
    buffer = io.BytesIO()
    image.save(buffer, format=image_format)
    return buffer.getvalue()


def _pdf(pages: list[list[str | bytes]]) -> bytes:
    """Mỗi trang là các khối từ trên xuống: chuỗi là chữ, bytes là hình."""
    doc = fitz.open()
    for blocks in pages:
        page = doc.new_page()
        top = 40
        for block in blocks:
            rect = fitz.Rect(50, top, 545, top + 90)
            if isinstance(block, str):
                page.insert_textbox(rect, block, fontsize=11)
            else:
                page.insert_image(rect, stream=block)
            top += 100
    data = doc.tobytes(deflate=True)
    doc.close()
    return data


async def _post(
    client: httpx.AsyncClient, headers: dict[str, str], name: str, data: bytes, mime: str
) -> httpx.Response:
    files = {"file": (name, data, mime)}
    return await client.post(f"{MATERIALS}/upload", headers=headers, files=files)


async def _upload(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    data: bytes,
    name: str = "sach.pdf",
    mime: str = "application/pdf",
) -> str:
    response = await _post(client, headers, name, data, mime)
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _images(
    client: httpx.AsyncClient, headers: dict[str, str], material_id: str
) -> list[dict[str, Any]]:
    response = await client.get(f"{MATERIALS}/{material_id}/images", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def _open(image: dict[str, Any]) -> Image.Image:
    data = await get_private_storage().download_bytes(signed_key(image["image_url"]))
    return Image.open(io.BytesIO(data))


async def _read(
    client: httpx.AsyncClient, headers: dict[str, str], material_id: str, start: int, end: int
) -> None:
    response = await client.post(
        f"{MATERIALS}/{material_id}/pages",
        headers=headers,
        json={"page_start": start, "page_end": end},
    )
    assert response.status_code == 200, response.text


async def test_pdf_images_go_to_the_section_above_them(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    data = _pdf(
        [
            [_picture(1), f"# Force\n{LINE}", _picture(2), f"# Mass\n{LINE}", _picture(3)],
            [f"# Energy\n{LINE}", _picture(4, image_format="JPEG")],
        ]
    )
    material_id = await _upload(client, user_headers, data)

    images = await _images(client, user_headers, material_id)

    # sec_01 là dòng "## Page 1", hình nằm trên mọi chữ thuộc mục đầu tiên của trang.
    assert [(i["section_code"], i["page_label"]) for i in images] == [
        ("sec_01", "Page 1"),
        ("sec_02", "Page 1"),
        ("sec_03", "Page 1"),
        ("sec_05", "Page 2"),
    ]
    for image in images:
        assert image["material_id"] == material_id
        assert signed_key(image["image_url"]).split("/")[-2] == "images"
        saved = await _open(image)
        assert (saved.format, saved.mode) == ("PNG", "RGB")
        assert saved.size == (image["width"], image["height"]) == (400, 300)


async def test_logos_duplicates_and_useless_images_are_dropped(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    logo, twice = _picture(1), _picture(2)
    plain = io.BytesIO()
    Image.new("RGB", (400, 300), (10, 120, 200)).save(plain, format="PNG")
    useless = [
        _picture(3, (400, 119)),  # cạnh ngắn
        _picture(4, (160, 160)),  # diện tích
        _picture(5, (1300, 150)),  # quá dài
        plain.getvalue(),  # một màu
    ]
    data = _pdf(
        [
            [LINE, logo, twice, *useless[:2]],
            [LINE, logo, twice, *useless[2:]],
            [LINE, logo],
        ]
    )
    material_id = await _upload(client, user_headers, data)

    [image] = await _images(client, user_headers, material_id)

    assert image["page_label"] == "Page 1"
    assert (await _open(image)).getpixel((20, 20)) == (200, 2, 40)


async def test_large_images_are_shrunk_and_huge_ones_skipped(
    client: httpx.AsyncClient, user_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    data = _pdf([[LINE, _picture(1, (3000, 1500))], [LINE, _picture(2, (3000, 3000))]])
    monkeypatch.setattr(material_images, "MAX_PIXELS", 5_000_000)
    material_id = await _upload(client, user_headers, data)

    [image] = await _images(client, user_headers, material_id)

    assert (image["width"], image["height"]) == (2000, 1000)


async def test_image_count_is_capped_per_material(
    client: httpx.AsyncClient, user_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(material_images, "MAX_IMAGES", 2)
    pages = [[f"{n}. {LINE}", _picture(n)] for n in range(1, 41)]
    material_id = await _upload(client, user_headers, _pdf(pages))

    await _read(client, user_headers, material_id, 1, 1)
    await _read(client, user_headers, material_id, 2, 4)

    assert [i["page_label"] for i in await _images(client, user_headers, material_id)] == [
        "Page 1",
        "Page 2",
    ]


async def test_scanned_page_is_not_an_image_but_its_small_figure_is(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    doc = fitz.open()
    scan = doc.new_page()
    # Trang scan cắt thành hai dải, mỗi dải dưới 80% trang.
    half = scan.rect.height / 2
    scan.insert_image(fitz.Rect(0, 0, 595, half), stream=_picture(1), keep_proportion=False)
    scan.insert_image(
        fitz.Rect(0, half, 595, 2 * half), stream=_picture(2), keep_proportion=False
    )
    figure = doc.new_page()
    figure.insert_image(fitz.Rect(50, 50, 450, 350), stream=_picture(3))
    searchable = doc.new_page()
    searchable.insert_image(searchable.rect, stream=_picture(4), keep_proportion=False)
    searchable.insert_textbox(fitz.Rect(50, 50, 545, 200), LINE * 2)
    searchable.insert_image(fitz.Rect(50, 300, 450, 600), stream=_picture(5))
    data = doc.tobytes(deflate=True)
    doc.close()

    material_id = await _upload(client, user_headers, data)

    images = await _images(client, user_headers, material_id)
    # Trang 3 có lớp chữ: bỏ ảnh chụp cả trang, vẫn giữ hình nhỏ.
    assert [i["page_label"] for i in images] == ["Page 2", "Page 3"]
    third = await _open(images[1])
    assert third.tobytes() == Image.open(io.BytesIO(_picture(5))).convert("RGB").tobytes()


async def test_transparent_pdf_image_gets_white_background(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    image = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    ImageDraw.Draw(image).rectangle((100, 100, 300, 200), fill=(0, 0, 255, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    material_id = await _upload(client, user_headers, _pdf([[LINE, buffer.getvalue()]]))

    [stored] = await _images(client, user_headers, material_id)

    saved = await _open(stored)
    assert saved.getpixel((5, 5)) == (255, 255, 255)
    assert saved.getpixel((200, 150)) == (0, 0, 255)


async def test_reading_pages_adds_only_their_images_without_logos(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    logo, shared = _picture(1), _picture(99)
    pages = [[f"{n}. {LINE}", logo, _picture(n + 1)] for n in range(1, 41)]
    pages[9].append(shared)
    pages[19].append(shared)
    material_id = await _upload(client, user_headers, _pdf(pages))
    assert await _images(client, user_headers, material_id) == []

    await _read(client, user_headers, material_id, 10, 11)
    first = await _images(client, user_headers, material_id)
    assert [i["page_label"] for i in first] == ["Page 10"] * 2 + ["Page 11"]

    await _read(client, user_headers, material_id, 9, 11)
    await _read(client, user_headers, material_id, 20, 20)

    images = await _images(client, user_headers, material_id)
    # Hình dùng lại ở trang 20 đã có từ trang 10; sắp theo số trang chứ không theo chữ.
    assert [i["page_label"] for i in images] == [
        "Page 9",
        "Page 10",
        "Page 10",
        "Page 11",
        "Page 20",
    ]
    assert len({signed_key(i["image_url"]) for i in images}) == 5


async def test_docx_images_follow_paragraph_order(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    doc = Document()
    doc.add_paragraph(f"# Force\n{LINE}")
    doc.add_picture(io.BytesIO(_picture(1)))
    doc.add_paragraph(f"# Mass\n{LINE}")
    doc.add_picture(io.BytesIO(_picture(2)))
    doc.add_picture(io.BytesIO(_picture(1)))  # lặp lại: giữ một
    doc.add_picture(io.BytesIO(_picture(3, (100, 100))))
    buffer = io.BytesIO()
    doc.save(buffer)
    material_id = await _upload(client, user_headers, buffer.getvalue(), "bai.docx", DOCX_TYPE)

    images = await _images(client, user_headers, material_id)

    assert [(i["section_code"], i["page_label"]) for i in images] == [
        ("sec_01", ""),
        ("sec_02", ""),
    ]


async def test_pptx_images_include_groups_and_drop_logos(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    prs = Presentation()
    for number in range(1, 4):
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        slide.shapes.title.text = f"Bai {number}"
        slide.shapes.add_picture(io.BytesIO(_picture(1)), 0, 0)
        if number == 2:
            group = slide.shapes.add_group_shape()
            group.shapes.add_picture(io.BytesIO(_picture(2)), 0, 0)
    buffer = io.BytesIO()
    prs.save(buffer)
    material_id = await _upload(client, user_headers, buffer.getvalue(), "bai.pptx", PPTX_TYPE)

    [image] = await _images(client, user_headers, material_id)

    assert (image["section_code"], image["page_label"]) == ("sec_02", "Slide 2")


async def test_shared_resources_do_not_turn_every_image_into_a_logo(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    # Nhiều PDF cho mọi trang dùng chung một danh sách tài nguyên chứa mọi hình.
    doc = fitz.open()
    xrefs = []
    for number in range(1, 5):
        page = doc.new_page()
        page.insert_textbox(fitz.Rect(50, 500, 545, 790), LINE)
        xrefs.append(page.insert_image(fitz.Rect(50, 50, 450, 350), stream=_picture(number)))
    shared = doc.get_new_xref()
    names = " ".join(f"/Im{n} {xref} 0 R" for n, xref in enumerate(xrefs))
    font = doc.get_new_xref()
    doc.update_object(font, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>")
    doc.update_object(shared, f"<</XObject<<{names}>>/Font<</F1 {font} 0 R>>>>")
    for number, page in enumerate(doc):
        content = doc.get_new_xref()
        doc.update_object(content, "<<>>")
        text = f"BT /F1 11 Tf 50 200 Td ({LINE}) Tj ET"
        doc.update_stream(content, f"q 400 0 0 300 50 400 cm /Im{number} Do Q {text}".encode())
        page.set_contents(content)
        doc.xref_set_key(page.xref, "Resources", f"{shared} 0 R")
    data = doc.tobytes(deflate=True)
    doc.close()

    material_id = await _upload(client, user_headers, data)

    images = await _images(client, user_headers, material_id)
    assert [i["page_label"] for i in images] == [f"Page {n}" for n in range(1, 5)]


async def test_oversized_pdf_image_is_never_decoded(
    client: httpx.AsyncClient, user_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
):
    def decode(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("không được giải nén ảnh quá lớn")

    monkeypatch.setattr(material_images, "MAX_PIXELS", 100_000)
    monkeypatch.setattr(fitz.Page, "get_image_rects", decode)

    material_id = await _upload(client, user_headers, _pdf([[LINE, _picture(1)]]))

    assert await _images(client, user_headers, material_id) == []


def test_oversized_picture_is_skipped(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(material_images, "MAX_PIXELS", 100_000)

    assert material_images.select_images([material_images.RawImage(_picture(1), 1, 0)]) == []


def test_unreadable_picture_formats_are_skipped(monkeypatch: pytest.MonkeyPatch):
    # Kể cả khi máy có Ghostscript, hình EPS trong tài liệu cũng không được chạy.
    monkeypatch.setattr(
        EpsImagePlugin, "Ghostscript", lambda *a, **k: Image.open(io.BytesIO(_picture(2))).convert("RGB").im
    )
    emf = b"\x01\x00\x00\x00" + b"\x00" * 200
    eps = b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 400 300\n"
    raws = [material_images.RawImage(data, 1, 0) for data in (emf, eps, _picture(1))]

    assert len(material_images.select_images(raws)) == 1


async def test_only_the_owner_sees_images(
    client: httpx.AsyncClient, user_headers: dict[str, str], admin_headers: dict[str, str]
):
    material_id = await _upload(client, user_headers, _pdf([[LINE, _picture(1)]]))

    for target in (material_id, str(uuid.uuid4())):
        response = await client.get(f"{MATERIALS}/{target}/images", headers=admin_headers)
        assert response.status_code == 404


async def test_parallel_reads_do_not_duplicate_images(
    real_sessions: async_sessionmaker[AsyncSession],
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    material_id = uuid.uuid4()
    key = f"materials/{committed_user.id}/{material_id}/sach.pdf"
    pages = [[f"{n}. {LINE}", _picture(n)] for n in range(1, 41)]
    await get_private_storage().upload_bytes(key, _pdf(pages))
    async with real_sessions() as db:
        db.add(
            LearningMaterial(
                id=material_id,
                user_id=committed_user.id,
                filename="sach.pdf",
                content_type="application/pdf",
                file_size=1,
                storage_key=key,
                page_count=40,
            )
        )
        await db.commit()

    barrier = asyncio.Barrier(2)
    describe = MaterialIndexer.describe_sections

    async def describe_together(self: MaterialIndexer, sections: list) -> list:
        await barrier.wait()
        return await describe(self, sections)

    monkeypatch.setattr(MaterialIndexer, "describe_sections", describe_together)

    async def read(start: int, end: int) -> None:
        async with real_sessions() as db:
            body = ReadPagesRequest(page_start=start, page_end=end)
            await materials_router.read_material_pages(material_id, body, committed_user, db)

    await asyncio.gather(read(10, 12), read(11, 13))

    async with real_sessions() as db:
        images = list(
            await db.scalars(select(MaterialImage).where(MaterialImage.material_id == material_id))
        )
        sections = {
            s.section_code: s.page_start
            for s in await db.scalars(
                select(MaterialSection).where(MaterialSection.material_id == material_id)
            )
        }
    assert sorted(i.page_label for i in images) == [f"Page {n}" for n in (10, 11, 12, 13)]
    assert all(i.page_label == f"Page {sections[i.section_code]}" for i in images)


def _encrypted_pdf() -> bytes:
    with fitz.open() as doc:
        doc.new_page()
        return doc.tobytes(
            encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="secret"
        )


def _empty_pdf() -> bytes:
    return (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
    )


OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 600


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("hong.pdf", b"not a pdf at all", "bị hỏng"),
        ("cut.pdf", make_pdf([LINE])[:40], "PDF"),
        ("khoa.pdf", _encrypted_pdf(), "mật khẩu"),
        ("rong.pdf", _empty_pdf(), "không có trang"),
        ("gia.docx", b"not a zip", "bị hỏng"),
        ("gia2.docx", make_pptx([("a", "b")]), "bị hỏng"),
        ("khoa.docx", OLE, "mật khẩu"),
        ("gia.pptx", make_docx(["a"]), "bị hỏng"),
        ("khoa.pptx", OLE, "mật khẩu"),
        ("rong.pptx", make_pptx([]), "không có slide"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_broken_files_get_a_clear_422(
    client: httpx.AsyncClient,
    user_headers: dict[str, str],
    name: str,
    data: bytes,
    message: str,
):
    response = await _post(client, user_headers, name, data, "application/octet-stream")

    assert response.status_code == 422, response.text
    assert message in response.json()["detail"]
    assert (await client.get(MATERIALS, headers=user_headers)).json() == []


async def test_control_characters_are_removed(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    text = b"# Luc\x00\n\nA\x00B\x07C\x0bD\tE\r\nF"
    material_id = await _upload(client, user_headers, text, "bai.txt", "text/plain")

    material = await db_session.get(LearningMaterial, uuid.UUID(material_id))
    assert material.extracted_text == "# Luc\n\nABC\nD\tE\nF"


def _letters(chunks: list[str]) -> str:
    return "".join("".join(chunks).split())


@pytest.mark.parametrize(
    "text",
    [
        "x" * 10_000,
        "word " * 2_000,
        ("A sentence without breaks. " * 400),
        "line of text\n" * 800,
        "## Title\n\n" + "y" * 7_000,
    ],
)
def test_long_sections_are_always_split(text: str):
    sections = DocumentProcessor._split_sections(text)

    assert len(sections) > 1
    assert all(0 < s["char_count"] == len(s["content"]) <= 3000 for s in sections)
    assert _letters([s["content"] for s in sections]) == _letters([text])
    assert [s["index"] for s in sections] == list(range(1, len(sections) + 1))


@pytest.mark.parametrize(
    ("separator", "ending"),
    [("\n\n", "first."), ("\n", "first."), (". ", "first."), (" ", "first")],
)
def test_split_prefers_natural_boundaries(separator: str, ending: str):
    head = "a " * 1_000 + "first" if separator != " " else "a" * 2_000 + " first"
    if separator == "\n\n":
        head, tail = head + ".", "b " * 200 + "\n" + "c " * 600
    elif separator == "\n":
        head, tail = head + ".", "b. " * 700
    else:
        tail = "b" * 2_000

    chunks = DocumentProcessor._split_long(head + separator + tail, 3000)

    assert chunks[0].endswith(ending)


async def test_local_copy_survives_deleting_the_source():
    storage = get_private_storage()
    await storage.upload_bytes("materials/a/x.png", b"picture")

    key = await storage.copy_key("materials/a/x.png", "/lectures/b/visuals/x.png")
    (storage.root / "materials/a/x.png").unlink()

    assert key == "lectures/b/visuals/x.png"
    assert await storage.download_bytes(key) == b"picture"
