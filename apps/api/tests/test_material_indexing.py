"""Đọc nền tài liệu cần OCR nhiều trang, và giới hạn độ dài trước khi gọi LLM (PR-PIPE-02)."""

import asyncio
import io
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from PIL import Image
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.database import get_db
from app.domains.auth.models import User
from app.domains.curricula import extraction
from app.domains.lectures import runs
from app.domains.materials import indexing, parser
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import IndexingStatus, LearningMaterial, MaterialSection
from app.domains.materials.ocr import OCRService
from app.main import app
from app.workers import materials as worker
from app.workers import reaper
from app.workers.settings import WorkerSettings
from tests.conftest import auth_headers
from tests.sample_files import make_image, make_pdf

Sessions = async_sessionmaker[AsyncSession]
MATERIALS = "/api/v1/materials"
FIRST_PAGES = ("Page 1", "Page 2", "Page 3")
LINE = "Newton's second law links net force, mass and acceleration of a body. "


class FakeQueue:
    def __init__(self) -> None:
        self.jobs: list[tuple] = []
        self.broken = False

    async def enqueue_job(self, name: str, *args, _job_id: str) -> None:
        if self.broken:
            raise ConnectionError("Redis is down")
        self.jobs.append((name, *args))


class FakeOCR:
    """Thay OCR thật. `errors` là các trang sẽ lỗi; `on_call` chạy trước khi trả lời."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.images: list[tuple[bytes, str]] = []
        self.errors: set[str] = set()
        self.blank = False
        self.on_call = None

    async def read(self, image_bytes: bytes, mime_type: str, page_label: str) -> str:
        self.calls.append(page_label)
        self.images.append((image_bytes, mime_type))
        if self.on_call:
            await self.on_call(page_label)
        if page_label in self.errors:
            raise RuntimeError("OCR sập")
        return "" if self.blank else f"Chữ của {page_label}."


@pytest.fixture
def ocr(monkeypatch: pytest.MonkeyPatch) -> FakeOCR:
    fake = FakeOCR()

    async def extract(self, *, image_bytes: bytes, mime_type: str, page_label: str) -> str:
        return await fake.read(image_bytes, mime_type, page_label)

    monkeypatch.setattr(OCRService, "extract_markdown_from_image", extract)
    return fake


@pytest.fixture
def queue(monkeypatch: pytest.MonkeyPatch) -> FakeQueue:
    fake = FakeQueue()

    async def get_pool() -> FakeQueue:
        return fake

    monkeypatch.setattr(indexing, "get_arq_pool", get_pool)
    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    return fake


@pytest.fixture
async def api(
    monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions, committed_user: User, ocr, queue
) -> AsyncGenerator[httpx.AsyncClient, None]:
    """API, worker và reaper đều dùng kết nối thật, mỗi lượt một session."""

    async def sessions() -> AsyncGenerator[AsyncSession, None]:
        async with real_sessions() as session:
            yield session

    monkeypatch.setattr(worker, "AsyncSessionLocal", real_sessions)
    monkeypatch.setattr(reaper, "AsyncSessionLocal", real_sessions)
    app.dependency_overrides[get_db] = sessions
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers=auth_headers(committed_user),
        ) as http:
            yield http
    finally:
        app.dependency_overrides.pop(get_db)


async def _upload(api: httpx.AsyncClient, data: bytes, name: str = "sach.pdf") -> dict:
    response = await api.post(f"{MATERIALS}/upload", files={"file": (name, data)})
    assert response.status_code == 201, response.text
    return response.json()


async def _upload_scan(api: httpx.AsyncClient, pages: int) -> dict:
    return await _upload(api, make_pdf([""] * pages))


async def _read(api: httpx.AsyncClient, material_id: str, start: int, end: int) -> httpx.Response:
    body = {"page_start": start, "page_end": end}
    return await api.post(f"{MATERIALS}/{material_id}/pages", json=body)


async def _get(api: httpx.AsyncClient, material_id: str) -> dict:
    response = await api.get(f"{MATERIALS}/{material_id}")
    assert response.status_code == 200
    return response.json()


async def _run_job(queue: FakeQueue) -> str:
    name, *args = queue.jobs.pop(0)
    assert name == "index_material_job"
    return await worker.index_material_job({}, *args)


def _pages(start: int, end: int) -> list[dict[str, int]]:
    return [{"page_start": start, "page_end": end}]


# --- Từ processing tới ready ---


async def test_long_scan_is_read_by_the_worker(api, ocr, queue, real_sessions):
    uploaded = await _upload_scan(api, 5)

    assert ocr.calls == []
    assert (uploaded["indexing_status"], uploaded["page_count"]) == ("processing", 5)
    assert (uploaded["pages_read"], uploaded["section_count"]) == ([], 0)
    assert uploaded["indexing_progress"] == {
        "page_start": 1,
        "page_end": 5,
        "ocr_done": 0,
        "ocr_total": 5,
    }

    assert await _run_job(queue) == "completed"

    ready = await _get(api, uploaded["id"])
    assert (ready["indexing_status"], ready["indexing_progress"]) == ("ready", None)
    assert (ready["pages_read"], ready["ocr_used"]) == (_pages(1, 5), True)
    async with real_sessions() as db:
        sections = await db.scalars(
            select(MaterialSection)
            .where(MaterialSection.material_id == uuid.UUID(uploaded["id"]))
            .order_by(MaterialSection.section_index)
        )
        assert [(s.section_code, s.content) for s in sections] == [
            (f"sec_{n:02d}", f"Chữ của Page {n}.") for n in range(1, 6)
        ]
        material = await db.get_one(LearningMaterial, uuid.UUID(uploaded["id"]))
        assert material.ocr_draft == {}


async def test_teacher_sees_how_many_pages_are_done(api, ocr, queue):
    uploaded = await _upload_scan(api, 5)
    done: list[int] = []

    async def pages_done() -> int:
        return (await _get(api, uploaded["id"]))["indexing_progress"]["ocr_done"]

    async def look(page_label: str) -> None:
        if page_label == "Page 5":
            # Chờ các trang trước được ghi lại. Máy chậm có thể lâu, nên không chờ một số giây cố định.
            async with asyncio.timeout(10):
                while (pages := await pages_done()) < 4:
                    await asyncio.sleep(0.05)
            done.append(pages)

    ocr.on_call = look
    await _run_job(queue)

    assert done == [4]


@pytest.mark.parametrize("pages", [["", "", ""], [LINE] * 10 + ["", "", ""]])
async def test_few_scanned_pages_are_read_at_once(api, queue, pages: list[str]):
    uploaded = await _upload(api, make_pdf(pages))

    assert uploaded["indexing_status"] == "ready"
    assert uploaded["pages_read"] == _pages(1, len(pages))
    assert queue.jobs == []


async def test_photo_set_is_read_from_the_original_photos(api, ocr, queue):
    widths = [100, 200, 300, 400]
    files = [("files", (f"{w}.png", make_image((w, 50)), "image/png")) for w in widths]
    response = await api.post(f"{MATERIALS}/upload", files=files)
    assert response.json()["indexing_status"] == "processing"

    await _run_job(queue)

    # Vẽ lại trang PDF thì ảnh sẽ to gấp đôi và là PNG.
    assert {mime for _, mime in ocr.images} == {"image/jpeg"}
    assert sorted(Image.open(io.BytesIO(data)).width for data, _ in ocr.images) == widths
    assert (await _get(api, response.json()["id"]))["pages_read"] == _pages(1, 4)


# --- Lỗi, đọc lại, worker chết ---


async def test_failed_reading_is_retried_without_paying_twice(api, ocr, queue):
    uploaded = await _upload_scan(api, 9)
    ocr.errors = {"Page 4"}
    # Ba trang đầu xong và được ghi lại rồi trang 4 mới lỗi.
    ocr.on_call = lambda label: asyncio.sleep(0 if label in FIRST_PAGES else 0.3)
    with pytest.raises(RuntimeError):
        await _run_job(queue)

    failed = await _get(api, uploaded["id"])
    assert failed["indexing_status"] == "failed"
    assert failed["indexing_error"] == "Hệ thống gặp lỗi khi đọc tài liệu."
    assert failed["indexing_progress"]["ocr_done"] == 3

    ocr.errors = set()
    ocr.calls.clear()
    again = await _read(api, uploaded["id"], 1, 9)
    assert again.json()["indexing_status"] == "processing"
    assert again.json()["indexing_progress"]["ocr_done"] == 3
    assert await _run_job(queue) == "completed"

    assert sorted(ocr.calls) == [f"Page {n}" for n in range(4, 10)]
    assert (await _get(api, uploaded["id"]))["pages_read"] == _pages(1, 9)


async def test_retry_with_few_pages_left_finishes_at_once(api, ocr, queue):
    uploaded = await _upload_scan(api, 5)
    ocr.errors = {"Page 5"}
    ocr.on_call = lambda label: asyncio.sleep(0.2 if label == "Page 5" else 0)
    with pytest.raises(RuntimeError):
        await _run_job(queue)

    ocr.errors = set()
    ocr.calls.clear()
    response = await _read(api, uploaded["id"], 1, 5)

    assert ocr.calls == ["Page 5"]
    assert queue.jobs == []
    body = response.json()
    assert (body["indexing_status"], body["indexing_error"]) == ("ready", None)
    assert body["pages_read"] == _pages(1, 5)


async def test_worker_shutdown_keeps_processing_and_the_next_try_continues(
    api, ocr, queue, real_sessions
):
    uploaded = await _upload_scan(api, 6)
    job = queue.jobs[0]
    reached = asyncio.Event()

    async def hang(page_label: str) -> None:
        if page_label == "Page 4":
            reached.set()
            await asyncio.Event().wait()

    ocr.on_call = hang
    task = asyncio.create_task(worker.index_material_job({}, *job[1:]))
    await asyncio.wait_for(reached.wait(), 10)
    await asyncio.sleep(0.3)  # các trang khác ghi xong bản nháp
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    async with real_sessions() as db:
        material = await db.get_one(LearningMaterial, uuid.UUID(uploaded["id"]))
        assert material.indexing_status == IndexingStatus.PROCESSING
        # Việc về lại hàng đợi thì tính như chưa bắt đầu, để reaper không coi là worker đã chết.
        assert material.indexing_started_at is None

    ocr.on_call = None
    ocr.calls.clear()
    assert await _run_job(queue) == "completed"
    assert ocr.calls == ["Page 4"]


async def test_worker_shutdown_after_the_material_was_deleted(api, ocr, queue, real_sessions):
    uploaded = await _upload_scan(api, 4)
    reached = asyncio.Event()

    async def hang(page_label: str) -> None:
        reached.set()
        await asyncio.Event().wait()

    ocr.on_call = hang
    task = asyncio.create_task(worker.index_material_job({}, *queue.jobs[0][1:]))
    await asyncio.wait_for(reached.wait(), 10)
    async with real_sessions() as db:
        await db.execute(
            delete(LearningMaterial).where(LearningMaterial.id == uuid.UUID(uploaded["id"]))
        )
        await db.commit()

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_timeout_marks_the_material_as_failed(api, ocr, queue, monkeypatch):
    uploaded = await _upload_scan(api, 4)
    monkeypatch.setattr(worker, "INDEX_TIMEOUT_SEC", 0.3)
    ocr.on_call = lambda label: asyncio.sleep(30)

    with pytest.raises(TimeoutError):
        await _run_job(queue)

    assert (await _get(api, uploaded["id"]))["indexing_error"] == "Đọc tài liệu quá lâu."


async def test_blank_scan_explains_the_problem(api, ocr, queue):
    uploaded = await _upload_scan(api, 4)
    ocr.blank = True

    with pytest.raises(Exception, match="Không đọc được chữ"):
        await _run_job(queue)

    failed = await _get(api, uploaded["id"])
    assert (failed["indexing_status"], failed["section_count"]) == ("failed", 0)
    assert "Không đọc được chữ nào" in failed["indexing_error"]


async def test_broken_queue_keeps_the_file_for_a_retry(api, queue):
    queue.broken = True
    uploaded = await _upload_scan(api, 4)
    assert uploaded["indexing_status"] == "failed"
    assert "đang bận" in uploaded["indexing_error"]

    queue.broken = False
    assert (await _read(api, uploaded["id"], 1, 4)).json()["indexing_status"] == "processing"
    assert await _run_job(queue) == "completed"


async def test_reaper_only_fails_readings_that_are_stuck(api, queue, real_sessions):
    lost, died, waiting, fresh = [(await _upload_scan(api, 4))["id"] for _ in range(4)]
    run_ids = {job[1]: job[2] for job in queue.jobs}
    old = datetime.now(UTC) - reaper.STALE_AFTER - timedelta(minutes=1)
    async with real_sessions() as db:
        for material_id in (lost, died, waiting):
            material = await db.get_one(LearningMaterial, uuid.UUID(material_id))
            material.indexing_updated_at = old
            material.indexing_started_at = old if material_id == died else None
        await db.commit()

    class FakeRedis:
        async def zscore(self, name: str, job_id: str) -> float | None:
            # Worker chết thì job vẫn nằm trong hàng đợi như đang chờ.
            queued = {f"material:{run_ids[died]}", f"material:{run_ids[waiting]}"}
            return 1.0 if job_id in queued else None

        async def exists(self, key: str) -> int:
            return 0

    assert await reaper.reap_stale_materials({"redis": FakeRedis()}) == 2
    assert await reaper.reap_stale_materials({"redis": FakeRedis()}) == 0

    states = [(await _get(api, i))["indexing_status"] for i in (lost, died, waiting, fresh)]
    assert states == ["failed", "failed", "processing", "processing"]


async def test_replaced_reading_does_not_write_anything(api, ocr, queue):
    uploaded = await _upload_scan(api, 4)
    old_job = queue.jobs.pop()
    async with worker.AsyncSessionLocal() as db:
        run_id = uuid.UUID(old_job[2])
        await indexing.fail(db, material_id=uuid.UUID(uploaded["id"]), run_id=run_id, reason="Lỗi")
    await _read(api, uploaded["id"], 1, 4)

    assert await worker.index_material_job({}, *old_job[1:]) == "stopped"
    assert ocr.calls == []
    assert await _run_job(queue) == "completed"


async def test_deleting_the_material_stops_the_reading(api, ocr, queue, real_sessions):
    uploaded = await _upload_scan(api, 12)

    async def remove(page_label: str) -> None:
        if page_label == "Page 3":
            async with real_sessions() as db:
                await db.execute(
                    delete(LearningMaterial).where(
                        LearningMaterial.id == uuid.UUID(uploaded["id"])
                    )
                )
                await db.commit()

    ocr.on_call = remove

    assert await _run_job(queue) == "stopped"
    assert len(ocr.calls) < 12
    assert (await api.get(f"{MATERIALS}/{uploaded['id']}")).status_code == 404


def test_job_is_registered_with_a_shorter_deadline():
    assert worker.index_material_job in WorkerSettings.functions
    assert worker.INDEX_TIMEOUT_SEC < WorkerSettings.job_timeout
    assert timedelta(seconds=worker.INDEX_TIMEOUT_SEC) < reaper.STALE_AFTER
    assert worker.OPTIONAL_OCR_TIMEOUT_SEC < worker.INDEX_TIMEOUT_SEC


# --- Đọc thêm trang và dùng tài liệu khi đang đọc ---


async def test_more_pages_while_reading(api, queue):
    material = await _upload_scan(api, 40)
    first = await _read(api, material["id"], 1, 10)
    assert first.json()["indexing_status"] == "processing"

    same = await _read(api, material["id"], 2, 8)
    other = await _read(api, material["id"], 5, 15)

    assert (same.status_code, same.json()["indexing_status"]) == (200, "processing")
    assert other.status_code == 409
    assert "đang đọc trang 1–10" in other.json()["detail"]
    assert len(queue.jobs) == 1

    await _run_job(queue)
    assert (await _read(api, material["id"], 5, 15)).json()["indexing_status"] == "processing"
    await _run_job(queue)
    assert (await _get(api, material["id"]))["pages_read"] == _pages(1, 15)


async def test_two_requests_at_once_start_one_reading(api, queue):
    material = await _upload_scan(api, 40)

    responses = await asyncio.gather(*(_read(api, material["id"], 1, 10) for _ in range(2)))

    assert [r.status_code for r in responses] == [200, 200]
    assert {r.json()["indexing_status"] for r in responses} == {"processing"}
    assert len(queue.jobs) == 1


async def test_lecture_waits_until_the_material_is_ready(api, queue, real_sessions):
    material = await _upload_scan(api, 5)
    created = await api.post("/api/v1/lectures", json={"material_id": material["id"]})
    assert created.status_code == 201, created.text
    lecture = f"/api/v1/lectures/{created.json()['id']}"

    for path in ("outline", "quick-create"):
        response = await api.post(f"{lecture}/{path}", json={})
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "not_ready"
        assert "đang đọc tài liệu" in response.json()["detail"]["message"]

    async with real_sessions() as db:
        await db.execute(
            update(LearningMaterial)
            .where(LearningMaterial.id == uuid.UUID(material["id"]))
            .values(indexing_status=IndexingStatus.FAILED, indexing_error="Lỗi thử.")
        )
        await db.commit()
    response = await api.post(f"{lecture}/outline", json={})
    assert response.status_code == 409
    assert "Lỗi thử." in response.json()["detail"]["message"]

    queue.jobs.clear()
    await _read(api, material["id"], 1, 5)
    await _run_job(queue)
    response = await api.post(f"{lecture}/outline", json={})
    assert response.status_code == 202, response.text


async def test_failing_to_read_more_pages_keeps_the_read_ones_usable(api, ocr, queue):
    material = await _upload_scan(api, 40)
    await _read(api, material["id"], 1, 3)
    source = {"source_page_start": 1, "source_page_end": 3}
    created = await api.post("/api/v1/lectures", json={"material_id": material["id"], **source})
    await _read(api, material["id"], 1, 12)
    ocr.errors = {"Page 4"}
    with pytest.raises(RuntimeError):
        await _run_job(queue)
    assert (await _get(api, material["id"]))["indexing_status"] == "failed"

    response = await api.post(f"/api/v1/lectures/{created.json()['id']}/outline", json={})

    assert response.status_code == 202, response.text


# --- Giới hạn độ dài và tần suất ---


@pytest.mark.parametrize(
    "text", ["# Mục\n\nChữ.\n\n" * (parser.MAX_SECTIONS + 1), "a" * (parser.MAX_TEXT_CHARS + 1)]
)
async def test_too_long_text_is_rejected_before_the_llm(api, monkeypatch, text: str):
    async def never(*_: object, **__: object) -> None:
        raise AssertionError("không được gọi LLM")

    monkeypatch.setattr(MaterialIndexer, "_summarize_section", never)

    response = await api.post(f"{MATERIALS}/upload", files={"file": ("a.md", text.encode())})

    assert response.status_code == 422
    assert "quá dài" in response.json()["detail"]
    assert (await api.get(MATERIALS)).json() == []


async def test_a_whole_textbook_is_accepted(api):
    lesson = "# Bài học\n\n" + "".join(f"## Phần {n}\n\n{LINE * 20}\n\n" for n in range(6))

    uploaded = await _upload(api, (lesson * 40).encode(), "sach.md")

    assert uploaded["section_count"] == 40 * 7


async def test_too_long_curriculum_is_rejected_before_charging(api):
    text = "x" * (extraction.CHUNK_CHARS * (extraction.MAX_CHUNKS + 2))
    response = await api.post(
        "/api/v1/curricula", data={"name": "Toán 6"}, files={"file": ("a.txt", text.encode())}
    )

    assert response.status_code == 422
    assert "quá dài" in response.json()["detail"]


async def test_garbage_stops_after_the_first_empty_chunks(monkeypatch: pytest.MonkeyPatch):
    calls = 0

    async def nothing(chunk: str, last_topic: str) -> dict:
        nonlocal calls
        calls += 1
        return {"items": []}

    monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
    monkeypatch.setattr(extraction, "_ask_llm", nothing)

    with pytest.raises(extraction.ExtractionError):
        await extraction.extract_items("rác\n" * (extraction.CHUNK_CHARS * 20 // 4))
    assert calls == extraction.MAX_EMPTY_CHUNKS


async def test_reading_is_limited_per_user(api):
    for number in range(20):
        response = await (
            _read(api, str(uuid.uuid4()), 1, 1)
            if number % 2
            else api.post(f"{MATERIALS}/upload", files={"file": ("a.md", b"# A")})
        )
        assert response.status_code != 429

    assert (await _read(api, str(uuid.uuid4()), 1, 1)).status_code == 429
    assert (await api.post(f"{MATERIALS}/upload")).status_code == 429
    assert (await api.get(MATERIALS)).status_code == 200
