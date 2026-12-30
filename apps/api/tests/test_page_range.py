"""Test chọn khoảng trang, gộp nhiều ảnh và xem trước trang."""

import asyncio
import base64
import io
import uuid
from typing import Any

import fitz
import httpx
import pytest
from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.storage import get_private_storage
from app.domains.auth.models import User
from app.domains.materials import indexing
from app.domains.materials import router as materials_router
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import LearningMaterial, MaterialSection
from app.domains.materials.ocr import OCRService
from app.domains.materials.parser import DocumentProcessor
from app.domains.materials.schemas import ReadPagesRequest
from tests.sample_files import (
    DOCX_TYPE,
    PPTX_TYPE,
    make_docx,
    make_image,
    make_pdf,
    make_pptx,
)

MATERIALS = "/api/v1/materials"
LINE = "Newton's second law links net force, mass and acceleration of a body. "


def _text_pdf(count: int) -> bytes:
    return make_pdf([f"Marker-{n}. {LINE}" for n in range(1, count + 1)])


async def _upload(
    client: httpx.AsyncClient, headers: dict[str, str], name: str, data: bytes, mime: str
) -> dict[str, Any]:
    response = await client.post(
        f"{MATERIALS}/upload", headers=headers, files={"file": (name, data, mime)}
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _upload_pdf(
    client: httpx.AsyncClient, headers: dict[str, str], data: bytes
) -> dict[str, Any]:
    return await _upload(client, headers, "sach.pdf", data, "application/pdf")


async def _read(
    client: httpx.AsyncClient, headers: dict[str, str], material_id: str, start: int, end: int
) -> httpx.Response:
    return await client.post(
        f"{MATERIALS}/{material_id}/pages",
        headers=headers,
        json={"page_start": start, "page_end": end},
    )


async def _sections(db: AsyncSession, material_id: str) -> list[MaterialSection]:
    result = await db.scalars(
        select(MaterialSection)
        .where(MaterialSection.material_id == uuid.UUID(material_id))
        .order_by(MaterialSection.section_index)
    )
    return list(result)


def _pages(*spans: tuple[int, int]) -> list[dict[str, int]]:
    return [{"page_start": start, "page_end": end} for start, end in spans]


@pytest.fixture
def ocr_pages(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """OCR giả: trả nội dung theo nhãn trang, ghi lại các nhãn đã được gọi trong `calls`."""
    replies: dict[str, str] = {}
    calls: list[str] = []

    async def fake(self: OCRService, *, image_bytes: bytes, mime_type: str, page_label: str) -> str:
        calls.append(page_label)
        return replies.get(page_label, f"Chữ của {page_label}.")

    monkeypatch.setattr(OCRService, "extract_markdown_from_image", fake)
    # Ở đây chỉ thử cách đọc; đọc nền nằm ở test_material_indexing.py.
    monkeypatch.setattr(indexing, "MAX_SYNC_OCR_PAGES", settings.OCR_MAX_PAGES)
    replies["calls"] = calls  # type: ignore[assignment]
    return replies


async def test_long_pdf_upload_only_counts_pages(
    client: httpx.AsyncClient, user_headers: dict[str, str], ocr_pages: dict
):
    body = await _upload_pdf(client, user_headers, make_pdf([""] * 31))

    assert (body["page_count"], body["pages_read"], body["section_count"]) == (31, [], 0)
    assert body["char_count"] == 0
    assert ocr_pages["calls"] == []


async def test_pdf_at_limit_is_read_at_upload(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    body = await _upload_pdf(client, user_headers, _text_pdf(settings.OCR_MAX_PAGES))

    assert body["pages_read"] == _pages((1, 30))
    assert body["section_count"] == 30


async def test_reading_ranges_appends_without_changing_old_sections(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    material = await _upload_pdf(client, user_headers, _text_pdf(150))

    first = await _read(client, user_headers, material["id"], 84, 88)
    assert first.status_code == 200
    assert first.json()["pages_read"] == _pages((84, 88))
    old = await _sections(db_session, material["id"])
    assert [(s.section_code, s.page_start, s.page_end, s.page_label) for s in old] == [
        (f"sec_{i:02d}", page, page, f"Page {page}") for i, page in enumerate(range(84, 89), 1)
    ]
    for section, page in zip(old, range(84, 89), strict=True):
        assert f"Marker-{page}." in section.content
    snapshot = [(s.id, s.section_code, s.heading, s.content) for s in old]

    second = await _read(client, user_headers, material["id"], 90, 92)
    assert second.json()["pages_read"] == _pages((84, 88), (90, 92))
    assert second.json()["section_count"] == 8
    new = await _sections(db_session, material["id"])
    assert [(s.id, s.section_code, s.heading, s.content) for s in new[:5]] == snapshot
    assert [s.section_code for s in new[5:]] == ["sec_06", "sec_07", "sec_08"]

    third = await _read(client, user_headers, material["id"], 89, 89)
    assert third.json()["pages_read"] == _pages((84, 92))


async def test_read_pages_are_not_read_again(
    client: httpx.AsyncClient, user_headers: dict[str, str], ocr_pages: dict
):
    material = await _upload_pdf(client, user_headers, make_pdf([""] * 150))

    await _read(client, user_headers, material["id"], 84, 88)
    ocr_pages["calls"].clear()
    response = await _read(client, user_headers, material["id"], 86, 90)

    assert response.json()["pages_read"] == _pages((84, 90))
    assert ocr_pages["calls"] == ["Page 89", "Page 90"]
    assert response.json()["section_count"] == 7

    ocr_pages["calls"].clear()
    assert (await _read(client, user_headers, material["id"], 85, 90)).status_code == 200
    assert ocr_pages["calls"] == []


async def test_old_material_without_pages_read_is_not_read_again(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    user_headers: dict[str, str],
    ocr_pages: dict,
):
    """Tải lên trước khi có pages_read: có mục nhưng không ghi trang nào đã đọc."""
    uploaded = await _upload_pdf(client, user_headers, make_pdf([""] * 3))
    material = await db_session.get_one(LearningMaterial, uuid.UUID(uploaded["id"]))
    material.pages_read = []
    await db_session.commit()
    before = [(s.id, s.section_code) for s in await _sections(db_session, uploaded["id"])]
    ocr_pages["calls"].clear()

    response = await _read(client, user_headers, uploaded["id"], 1, 2)

    assert response.status_code == 200
    assert (response.json()["pages_read"], response.json()["section_count"]) == ([], 3)
    assert ocr_pages["calls"] == []
    after = [(s.id, s.section_code) for s in await _sections(db_session, uploaded["id"])]
    assert after == before


async def test_document_map_and_context_follow_page_order_and_range(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    material = await _upload_pdf(client, user_headers, _text_pdf(150))
    await _read(client, user_headers, material["id"], 90, 92)
    await _read(client, user_headers, material["id"], 84, 88)
    indexer = MaterialIndexer()
    material_id = uuid.UUID(material["id"])

    document_map = await indexer.get_document_map(db_session, material_id)
    positions = [document_map.index(f"[Page {n}]") for n in (84, 88, 90, 92)]
    assert positions == sorted(positions)

    ranged = await indexer.get_document_map(db_session, material_id, page_start=88, page_end=90)
    assert [n for n in range(84, 93) if f"[Page {n}]" in ranged] == [88, 90]

    # sec_01 là trang 90, nằm ngoài khoảng; dự phòng 4 mục đầu cũng phải nằm trong khoảng.
    context, citations = await indexer.fetch_grounded_context(
        db_session,
        material_id=material_id,
        section_codes=["sec_01"],
        page_start=84,
        page_end=88,
    )
    assert [c.split(":")[0] for c in citations] == [
        f"sec_{i:02d} (Page {page})" for i, page in zip(range(4, 8), range(84, 88), strict=True)
    ]
    assert "Marker-90." not in context


async def test_vector_search_stays_inside_range(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    material = await _upload_pdf(client, user_headers, _text_pdf(5))
    vector = [1.0] + [0.0] * (settings.EMBEDDING_DIM - 1)
    for section in await _sections(db_session, material["id"]):
        section.embedding = vector
    await db_session.commit()

    class _Indexer(MaterialIndexer):
        async def _embed_text(self, text: str) -> list[float]:
            return vector

    indexer = _Indexer()
    indexer._embed_client = object()  # type: ignore[assignment]
    _, citations = await indexer.fetch_grounded_context(
        db_session,
        material_id=uuid.UUID(material["id"]),
        section_codes=["sec_02"],
        semantic_query="lực",
        extra_semantic_k=5,
        page_start=2,
        page_end=3,
    )
    assert sorted(c.split(":")[0] for c in citations) == ["sec_02 (Page 2)", "sec_03 (Page 3)"]


async def test_vector_search_is_not_crowded_out_by_other_materials(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
):
    """Tài liệu khác có rất nhiều mục giống câu hỏi hơn, nhưng vẫn phải tìm đủ trong tài liệu này."""

    def vector(x: float, y: float) -> list[float]:
        return [x, y] + [0.0] * (settings.EMBEDDING_DIM - 2)

    other_sections = [
        MaterialSection(section_code=f"sec_{i}", section_index=i, embedding=vector(1.0, i / 1000))
        for i in range(200)
    ]
    db_session.add(
        LearningMaterial(
            user_id=normal_user.id,
            filename="khac.pdf",
            content_type="application/pdf",
            file_size=1,
            storage_key="khac.pdf",
            sections=other_sections,
        )
    )
    await db_session.commit()
    material = await _upload_pdf(client, user_headers, _text_pdf(5))
    for section in await _sections(db_session, material["id"]):
        section.embedding = vector(0.0, 1.0)
    await db_session.commit()
    # Ép PostgreSQL ưu tiên chỉ mục HNSW như khi kho tài liệu đã lớn. Tắt iterative_scan vì nó
    # che bớt lỗi tùy lúc, nhưng không bảo đảm lần nào cũng tìm đủ.
    planner_options = ("enable_seqscan", "enable_bitmapscan", "enable_sort")
    for option in (*planner_options, "hnsw.iterative_scan"):
        await db_session.execute(text(f"SET LOCAL {option} = off"))

    class _Indexer(MaterialIndexer):
        async def _embed_text(self, text: str) -> list[float]:
            return vector(1.0, 0.0)

    indexer = _Indexer()
    indexer._embed_client = object()  # type: ignore[assignment]
    _, citations = await indexer.fetch_grounded_context(
        db_session,
        material_id=uuid.UUID(material["id"]),
        section_codes=["sec_01"],
        semantic_query="lực",
        extra_semantic_k=2,
    )
    assert len(citations) == 3


async def test_headings_carry_over_to_following_pages(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    user_headers: dict[str, str],
    ocr_pages: dict,
):
    ocr_pages.update(
        {
            "Page 2": "# Định luật II Newton\n\nPhát biểu.",
            "Page 3": "Phần nối tiếp.",
            "Page 4": "Ví dụ.\n\n## Bài tập\n\nCâu 1.",
            "Page 5": "Câu 2.",
            "Page 7": "Trang rời.",
        }
    )
    material = await _upload_pdf(client, user_headers, make_pdf([""] * 40))

    await _read(client, user_headers, material["id"], 2, 4)
    await _read(client, user_headers, material["id"], 5, 5)
    await _read(client, user_headers, material["id"], 7, 7)

    sections = await _sections(db_session, material["id"])
    assert [(s.page_start, s.heading) for s in sections] == [
        (2, "Định luật II Newton"),
        (3, "Định luật II Newton"),
        (4, "Định luật II Newton"),
        (4, "Bài tập"),
        (5, "Bài tập"),  # lấy từ lần đọc trước
        (7, "Page 7"),  # trang 6 chưa đọc
    ]
    assert {s.page_label for s in sections if s.page_start == 4} == {"Page 4"}


async def test_blank_range_writes_nothing(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    user_headers: dict[str, str],
    ocr_pages: dict,
):
    ocr_pages.update({"Page 3": "", "Page 4": ""})
    material = await _upload_pdf(client, user_headers, make_pdf([""] * 40))

    response = await _read(client, user_headers, material["id"], 3, 4)

    assert response.status_code == 422
    assert "Không đọc được chữ" in response.json()["detail"]
    [listed] = (await client.get(MATERIALS, headers=user_headers)).json()
    assert (listed["pages_read"], listed["section_count"]) == ([], 0)
    assert await _sections(db_session, material["id"]) == []


@pytest.mark.parametrize(
    ("start", "end", "message"),
    [
        (10, 9, "Trang đầu phải nhỏ hơn"),
        (38, 41, "chỉ có 40 trang"),
        (1, 31, "tối đa 30 trang"),
    ],
)
async def test_invalid_ranges_are_rejected(
    client: httpx.AsyncClient,
    user_headers: dict[str, str],
    start: int,
    end: int,
    message: str,
):
    material = await _upload_pdf(client, user_headers, _text_pdf(40))

    response = await _read(client, user_headers, material["id"], start, end)

    assert response.status_code == 422
    assert message in response.json()["detail"]


async def test_file_without_pages_cannot_be_read_by_range(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    for name, data, mime in [
        ("bai.md", b"# A\n\nNoi dung", "text/markdown"),
        ("bai.docx", make_docx(["Noi dung"]), DOCX_TYPE),
    ]:
        material = await _upload(client, user_headers, name, data, mime)
        assert material["pages_read"] == []
        response = await _read(client, user_headers, material["id"], 1, 1)
        assert response.status_code == 422
        assert "không chia trang" in response.json()["detail"]
        preview = await client.get(
            f"{MATERIALS}/{material['id']}/pages/1/preview", headers=user_headers
        )
        assert preview.status_code == 422


async def test_other_users_cannot_read_or_preview(
    client: httpx.AsyncClient, user_headers: dict[str, str], admin_headers: dict[str, str]
):
    material = await _upload_pdf(client, user_headers, _text_pdf(2))

    for material_id in (material["id"], str(uuid.uuid4())):
        read = await _read(client, admin_headers, material_id, 1, 1)
        preview = await client.get(
            f"{MATERIALS}/{material_id}/pages/1/preview", headers=admin_headers
        )
        detail = await client.get(f"{MATERIALS}/{material_id}", headers=admin_headers)
        assert {r.status_code for r in (read, preview, detail)} == {404}


async def test_preview_returns_small_private_image(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    pdf = await _upload_pdf(client, user_headers, _text_pdf(40))
    photo = await _upload(
        client, user_headers, "trang.png", make_image((1600, 1200)), "image/png"
    )

    for material, page in ((pdf, 40), (photo, 1)):
        response = await client.get(
            f"{MATERIALS}/{material['id']}/pages/{page}/preview", headers=user_headers
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/jpeg"
        assert response.headers["cache-control"] == "private"
        assert Image.open(io.BytesIO(response.content)).width == 480

    for page in (0, 41):
        response = await client.get(
            f"{MATERIALS}/{pdf['id']}/pages/{page}/preview", headers=user_headers
        )
        assert response.status_code == 404


async def test_thumbnails_come_in_batches(
    client: httpx.AsyncClient, user_headers: dict[str, str], admin_headers: dict[str, str]
):
    pdf = await _upload_pdf(client, user_headers, _text_pdf(20))
    url = f"{MATERIALS}/{pdf['id']}/thumbnails"

    first = await client.get(url, headers=user_headers, params={"page_start": 1})
    assert first.status_code == 200
    assert [item["page"] for item in first.json()] == list(range(1, 13))
    prefix, data = first.json()[0]["image"].split(",")
    assert prefix == "data:image/jpeg;base64"
    assert Image.open(io.BytesIO(base64.b64decode(data))).width == 160

    rest = await client.get(url, headers=user_headers, params={"page_start": 13})
    assert [item["page"] for item in rest.json()] == list(range(13, 21))

    for page, status in ((0, 422), (21, 404)):
        response = await client.get(url, headers=user_headers, params={"page_start": page})
        assert response.status_code == status
    other = await client.get(url, headers=admin_headers, params={"page_start": 1})
    assert other.status_code == 404


async def test_thumbnails_are_only_for_pdf(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    data = make_pptx([("Mở đầu", "a"), ("Luyện tập", "b")])
    material = await _upload(client, user_headers, "bai.pptx", data, PPTX_TYPE)
    response = await client.get(
        f"{MATERIALS}/{material['id']}/thumbnails", headers=user_headers, params={"page_start": 1}
    )
    assert response.status_code == 422


async def test_pptx_slides_are_pages(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict[str, str]
):
    data = make_pptx([("Mở đầu", "a"), ("Luyện tập", "b")])
    material = await _upload(client, user_headers, "bai.pptx", data, PPTX_TYPE)

    assert material["pages_read"] == _pages((1, 2))
    sections = await _sections(db_session, material["id"])
    assert [(s.page_start, s.page_end, s.page_label) for s in sections] == [
        (1, 1, "Slide 1"),
        (2, 2, "Slide 2"),
    ]
    preview = await client.get(
        f"{MATERIALS}/{material['id']}/pages/1/preview", headers=user_headers
    )
    assert preview.status_code == 422


def _photos(*specs: tuple[str, tuple[int, int]]) -> list[tuple[str, tuple[str, bytes, str]]]:
    return [("files", (name, make_image(size), "image/png")) for name, size in specs]


async def test_photos_become_one_material_in_order(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    user_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    running = peak = 0

    async def fake(self: OCRService, *, image_bytes: bytes, mime_type: str, page_label: str) -> str:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        width = Image.open(io.BytesIO(image_bytes)).width
        # Ảnh đầu xong sau cùng, để kết quả không thể dựa vào thứ tự hoàn thành.
        await asyncio.sleep((600 - width) / 10_000)
        running -= 1
        return f"Ảnh rộng {width}."

    monkeypatch.setattr(OCRService, "extract_markdown_from_image", fake)
    monkeypatch.setattr(indexing, "MAX_SYNC_OCR_PAGES", settings.OCR_MAX_PAGES)
    widths = [100, 200, 300, 400, 500]
    files = _photos(*[(f"anh{w}.png", (w, 50)) for w in widths])

    response = await client.post(f"{MATERIALS}/upload", headers=user_headers, files=files)

    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["filename"], body["content_type"]) == ("anh100.pdf", "application/pdf")
    assert (body["page_count"], body["pages_read"]) == (5, _pages((1, 5)))
    assert peak == 3
    sections = await _sections(db_session, body["id"])
    assert [(s.page_label, s.content) for s in sections] == [
        (f"Page {i}", f"Ảnh rộng {w}.") for i, w in enumerate(widths, 1)
    ]
    material = await db_session.get(LearningMaterial, uuid.UUID(body["id"]))
    with fitz.open(stream=await get_private_storage().download_bytes(material.storage_key)) as pdf:
        assert [page.rect.width for page in pdf] == widths
    preview = await client.get(
        f"{MATERIALS}/{body['id']}/pages/3/preview", headers=user_headers
    )
    assert preview.status_code == 200


async def _assert_upload_rejected(
    client: httpx.AsyncClient, headers: dict[str, str], files: list, status_code: int
) -> str:
    response = await client.post(f"{MATERIALS}/upload", headers=headers, files=files)
    assert response.status_code == status_code, response.text
    assert (await client.get(MATERIALS, headers=headers)).json() == []
    return response.json()["detail"]


async def test_bad_photo_sets_are_rejected(
    client: httpx.AsyncClient, user_headers: dict[str, str], ocr_pages: dict
):
    photo = ("files", ("a.png", make_image(), "image/png"))
    pdf = ("files", ("b.pdf", _text_pdf(1), "application/pdf"))
    broken = ("files", ("c.jpg", b"not an image", "image/jpeg"))

    await _assert_upload_rejected(client, user_headers, [photo, pdf], 400)
    await _assert_upload_rejected(client, user_headers, [photo] * 31, 422)
    detail = await _assert_upload_rejected(client, user_headers, [photo, broken], 422)
    assert "Ảnh thứ 2" in detail
    half = b"a" * (materials_router.MAX_UPLOAD_BYTES // 2 + 1)
    big = ("files", ("d.png", half, "image/png"))
    await _assert_upload_rejected(client, user_headers, [big, big], 413)
    assert ocr_pages["calls"] == []


async def test_sidecar_receives_only_the_chosen_pages(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    sent: list[int] = []

    async def fake_post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        with fitz.open(stream=kwargs["files"]["file"][1]) as doc:
            sent.append(len(doc))
        return httpx.Response(
            200, json={"markdown": "# Bài 1\n\nNội dung."}, request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(settings, "PARSER_BACKEND", "docling_http")
    monkeypatch.setattr(settings, "PARSER_SERVICE_URL", "http://sidecar")
    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    result = await DocumentProcessor().process(
        filename="sach.pdf", content=_text_pdf(40), page_range=(5, 8)
    )

    assert sent == [4]
    assert result.page_count == 40
    assert result.pages_read == _pages((5, 8))
    assert [(s["page_start"], s["page_end"]) for s in result.sections] == [(5, 8)]


async def test_parallel_reads_do_not_duplicate_sections(
    real_sessions: async_sessionmaker[AsyncSession],
    committed_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    material_id = uuid.uuid4()
    key = f"materials/{committed_user.id}/{material_id}/sach.pdf"
    await get_private_storage().upload_bytes(key, _text_pdf(40))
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

    # Cả hai yêu cầu cùng đọc xong rồi mới được ghi.
    barrier = asyncio.Barrier(2)
    describe = MaterialIndexer.describe_sections

    async def describe_together(self: MaterialIndexer, sections: list) -> list:
        await barrier.wait()
        return await describe(self, sections)

    monkeypatch.setattr(MaterialIndexer, "describe_sections", describe_together)

    async def read() -> None:
        async with real_sessions() as db:
            await materials_router.read_material_pages(
                material_id, ReadPagesRequest(page_start=10, page_end=12), committed_user, db
            )

    await asyncio.gather(read(), read())

    async with real_sessions() as db:
        sections = await _sections(db, str(material_id))
        material = await db.get(LearningMaterial, material_id)
    assert [(s.section_code, s.page_start) for s in sections] == [
        ("sec_01", 10),
        ("sec_02", 11),
        ("sec_03", 12),
    ]
    assert material.pages_read == _pages((10, 12))
