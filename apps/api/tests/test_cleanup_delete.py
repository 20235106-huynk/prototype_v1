"""Xóa bài giảng, học liệu, chương trình dạy và dọn file (PR-PIPE-09)."""

import asyncio
import uuid
from collections.abc import AsyncGenerator, Coroutine
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.database import get_db
from app.core.storage import (
    FilesNotDeletedError,
    LocalStorageProvider,
    S3StorageProvider,
    StorageProvider,
    get_private_storage,
    get_storage,
)
from app.domains.auth.models import User, UserRole
from app.domains.cleanup import SECOND_PASS_DELAY
from app.domains.credits.models import CreditTransaction, CreditTransactionType
from app.domains.curricula import service as curricula
from app.domains.curricula.models import Curriculum, CurriculumItem, CurriculumStatus
from app.domains.lectures import duplicate, runs
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.pricing import free_runs_left
from app.domains.lectures.video_files import video_file_key
from app.domains.materials.models import LearningMaterial, MaterialImage, MaterialSection
from app.main import app
from app.workers import common
from app.workers.cleanup import remove_deleted_files
from app.workers.common import VIDEO_RUN_TIMEOUT_SEC
from app.workers.settings import WorkerSettings
from tests.conftest import auth_headers

Sessions = async_sessionmaker[AsyncSession]
API = "/api/v1"


@pytest.fixture
async def api(real_sessions: Sessions) -> AsyncGenerator[httpx.AsyncClient, None]:
    """Mỗi yêu cầu một kết nối thật, như khi chạy thật."""

    async def sessions() -> AsyncGenerator[AsyncSession, None]:
        async with real_sessions() as session:
            yield session

    app.dependency_overrides[get_db] = sessions
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as http:
            yield http
    finally:
        app.dependency_overrides.pop(get_db)


@pytest.fixture
def headers(committed_user: User) -> dict[str, str]:
    return auth_headers(committed_user)


async def _save(sessions: Sessions, *rows: Any) -> None:
    async with sessions() as db:
        for row in rows:
            db.add(row)
            await db.flush()
        await db.commit()


def _deck(*keys: str | None, **first: Any) -> dict:
    slides = [
        {"slide_id": f"s{i}", "slide_number": i, "title": f"Slide {i}", "image_key": key}
        for i, key in enumerate(keys, 1)
    ]
    slides[0] |= first
    return {"deck_title": "Bộ", "slides": slides}


async def _lecture(sessions: Sessions, user: User, **fields: Any) -> Lecture:
    fields = {"id": uuid.uuid4(), "title": "Quang hợp"} | fields
    lecture = Lecture(user_id=user.id, **fields)
    await _save(sessions, lecture)
    return lecture


async def _run(sessions: Sessions, lecture: Lecture, **fields: Any) -> LectureJob:
    fields = {"kind": RunKind.VIDEO, "status": LectureJobStatus.COMPLETED} | fields
    job = LectureJob(id=uuid.uuid4(), lecture_id=lecture.id, user_id=lecture.user_id, **fields)
    await _save(sessions, job)
    return job


async def _material(sessions: Sessions, user: User) -> tuple[LearningMaterial, str]:
    """Tài liệu có file gốc và một hình đã tách. Trả kèm khóa của hình."""
    material_id = uuid.uuid4()
    folder = f"materials/{user.id}/{material_id}"
    source = await get_private_storage().upload_bytes(f"{folder}/sach.pdf", b"pdf")
    image = await get_private_storage().upload_bytes(f"{folder}/images/a.png", b"hinh")
    material = LearningMaterial(
        id=material_id,
        user_id=user.id,
        filename="sach.pdf",
        content_type="application/pdf",
        file_size=3,
        storage_key=source,
    )
    section = MaterialSection(material_id=material_id, section_code="sec_01", section_index=1)
    picture = MaterialImage(material_id=material_id, storage_key=image, width=1, height=1)
    await _save(sessions, material, section, picture)
    return material, image


async def _exists(storage: StorageProvider, key: str) -> bool:
    try:
        await storage.download_bytes(key)
    except FileNotFoundError:
        return False
    return True


async def _count(sessions: Sessions, model: type, *where: Any) -> int:
    async with sessions() as db:
        return await db.scalar(select(func.count()).select_from(model).where(*where))


async def _waits(work: Coroutine[Any, Any, Any]) -> asyncio.Task:
    """Chạy `work` và chắc là nó đang phải chờ khóa."""
    task = asyncio.create_task(work)
    done, _ = await asyncio.wait({task}, timeout=0.5)
    assert not done
    return task


# --- Kho file ---

BAD_PREFIXES = ["", "/", "lectures/", "lectures/1", "/lectures/1/", "lectures/../x/", "../x/"]
BAD_PREFIXES += ["lectures//", "lectures/./", "lectures\\1/", ".."]


@pytest.mark.parametrize("prefix", BAD_PREFIXES)
@pytest.mark.parametrize("provider", [LocalStorageProvider, S3StorageProvider])
async def test_dangerous_prefixes_are_refused(provider: type[StorageProvider], prefix: str):
    with pytest.raises(ValueError):
        await provider().delete_prefix(prefix)


@pytest.mark.parametrize("key", ["", "/", "a", "lectures/1/", "/lectures/1/a", "lectures/../a"])
@pytest.mark.parametrize("provider", [LocalStorageProvider, S3StorageProvider])
async def test_dangerous_keys_are_refused(provider: type[StorageProvider], key: str):
    with pytest.raises(ValueError):
        await provider().delete_key(key)


@pytest.fixture
def local(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> LocalStorageProvider:
    monkeypatch.setattr(settings, "LOCAL_STORAGE_DIR", str(tmp_path / "kho"))
    return LocalStorageProvider()


async def test_local_prefix_does_not_touch_similar_names(local: LocalStorageProvider):
    for key in ("lectures/1/a.png", "lectures/1/audio/b.wav", "lectures/10/a.png"):
        await local.upload_bytes(key, b"x")

    await local.delete_prefix("lectures/1/")
    await local.delete_prefix("lectures/khong-co/")

    assert not (local.root / "lectures/1").exists()
    assert await _exists(local, "lectures/10/a.png")

    await local.delete_key("lectures/10/a.png")
    await local.delete_key("lectures/10/a.png")
    assert not await _exists(local, "lectures/10/a.png")


async def test_local_delete_never_follows_links_out(local: LocalStorageProvider, tmp_path: Path):
    outside = tmp_path / "ngoai"
    outside.mkdir()
    (outside / "quan-trong.txt").write_text("x")
    (local.root / "lectures").mkdir()
    (local.root / "lectures" / "1").symlink_to(outside)

    with pytest.raises(ValueError):
        await local.delete_prefix("lectures/1/")
    with pytest.raises(ValueError):
        await local.delete_key("lectures/1/quan-trong.txt")

    # Liên kết nằm bên trong thư mục bị xóa: chỉ gỡ liên kết.
    await local.upload_bytes("lectures/2/a.png", b"x")
    (local.root / "lectures/2/link").symlink_to(outside)
    await local.delete_prefix("lectures/2/")
    assert (outside / "quan-trong.txt").exists()


@pytest.mark.parametrize("key", ["../ngoai/a.txt", "lectures/../../ngoai/a.txt", "link/a.txt", ""])
async def test_local_never_reads_or_writes_outside(
    local: LocalStorageProvider, tmp_path: Path, key: str
):
    outside = tmp_path / "ngoai"
    outside.mkdir()
    (outside / "a.txt").write_text("cũ")
    (local.root / "link").symlink_to(outside)

    with pytest.raises(ValueError):
        await local.download_bytes(key)
    with pytest.raises(ValueError):
        await local.upload_bytes(key, b"x")
    assert (outside / "a.txt").read_text() == "cũ"


class FakeS3:
    """Client S3 giả, có phân trang và lỗi từng khóa như S3 thật."""

    def __init__(self, keys: list[str], broken: frozenset[str] = frozenset()) -> None:
        self.keys, self.broken = sorted(keys), broken
        self.batches: list[int] = []
        self.ignore_prefix = False

    async def __aenter__(self) -> "FakeS3":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def list_objects_v2(
        self, *, Bucket: str, Prefix: str, ContinuationToken: str = "0"
    ) -> dict:
        found = [k for k in self.keys if self.ignore_prefix or k.startswith(Prefix)]
        start = int(ContinuationToken)
        page: dict = {"IsTruncated": start + 1000 < len(found)}
        if found:  # S3 bỏ hẳn Contents khi không có file nào
            page["Contents"] = [{"Key": key} for key in found[start : start + 1000]]
        if page["IsTruncated"]:
            page["NextContinuationToken"] = str(start + 1000)
        return page

    async def delete_objects(self, *, Bucket: str, Delete: dict) -> dict:
        keys = {item["Key"] for item in Delete["Objects"]}
        assert len(keys) <= 1000
        self.batches.append(len(keys))
        self.keys = [k for k in self.keys if k not in keys or k in self.broken]
        errors = [{"Key": k, "Code": "InternalError"} for k in sorted(keys & self.broken)]
        return {"Errors": errors} if errors else {}


def _s3(monkeypatch: pytest.MonkeyPatch, fake: FakeS3) -> S3StorageProvider:
    provider = S3StorageProvider()
    monkeypatch.setattr(provider._session, "client", lambda **_: fake)
    return provider


async def test_s3_deletes_every_page_in_batches(monkeypatch: pytest.MonkeyPatch):
    fake = FakeS3([f"lectures/1/{i:04}.png" for i in range(2345)] + ["lectures/10/a.png"])

    await _s3(monkeypatch, fake).delete_prefix("lectures/1/")

    assert fake.keys == ["lectures/10/a.png"]
    assert fake.batches == [1000, 1000, 345]


async def test_s3_empty_folder_sends_no_delete(monkeypatch: pytest.MonkeyPatch):
    fake = FakeS3(["lectures/10/a.png"])
    await _s3(monkeypatch, fake).delete_prefix("lectures/1/")
    assert fake.batches == []


async def test_s3_reports_each_key_it_could_not_delete(monkeypatch: pytest.MonkeyPatch):
    keys = [f"lectures/1/{i:04}.png" for i in range(1500)]
    fake = FakeS3(keys, broken=frozenset({keys[3]}))

    with pytest.raises(FilesNotDeletedError, match=r"lectures/1/0003\.png \(InternalError\)"):
        await _s3(monkeypatch, fake).delete_prefix("lectures/1/")

    # Lỗi ở lô đầu không chặn lô sau.
    assert fake.keys == [keys[3]]


async def test_s3_that_ignores_the_prefix_deletes_nothing(monkeypatch: pytest.MonkeyPatch):
    fake = FakeS3(["lectures/1/a.png", "lectures/2/a.png"])
    fake.ignore_prefix = True
    with pytest.raises(RuntimeError):
        await _s3(monkeypatch, fake).delete_prefix("lectures/1/")
    assert len(fake.keys) == 2 and fake.batches == []


# --- Xóa bài giảng ---


async def test_deleting_a_lecture_removes_files_but_keeps_the_ledger(
    api, headers, real_sessions: Sessions, committed_user: User, cleanup_queue: list
):
    item = CurriculumItem(id=uuid.uuid4(), item_index=0, lesson_title="Bài một")
    curriculum = Curriculum(user_id=committed_user.id, name="Sinh 10", items=[item])
    await _save(real_sessions, curriculum)
    lecture = await _lecture(
        real_sessions, committed_user, share_token=uuid.uuid4().hex, curriculum_item_id=item.id
    )
    copy = await _lecture(real_sessions, committed_user, source_lecture_id=lecture.id)
    job_id = uuid.uuid4()
    video = video_file_key(lecture.id, job_id)
    await _save(
        real_sessions,
        LectureJob(
            id=job_id,
            lecture_id=lecture.id,
            user_id=committed_user.id,
            kind=RunKind.VIDEO,
            status=LectureJobStatus.COMPLETED,
            video_key=video,
        ),
        CreditTransaction(
            user_id=committed_user.id,
            lecture_job_id=job_id,
            amount=-15,
            balance_after=15,
            tx_type=CreditTransactionType.JOB_CHARGE,
        ),
    )
    media = [f"lectures/{lecture.id}/visuals/a.png", f"lectures/{lecture.id}/audio/b.wav"]
    # File cũ chưa chuyển khỏi kho công khai cũng phải mất.
    public = media
    private = [video, f"lectures/{lecture.id}/videos/cu.mp4", *media]
    other = f"lectures/{copy.id}/visuals/a.png"
    for key in public:
        await get_storage().upload_bytes(key, b"x")
    for key in (*private, other):
        await get_private_storage().upload_bytes(key, b"x")
    share = f"{API}/share/{lecture.share_token}"
    assert (await api.get(share)).status_code == 200

    url = f"{API}/lectures/{lecture.id}"
    assert (await api.delete(url, headers=headers)).status_code == 204

    assert not any([await _exists(get_storage(), key) for key in public])
    assert not any([await _exists(get_private_storage(), key) for key in private])
    assert await _exists(get_private_storage(), other)
    assert (await api.get(share)).status_code == 404
    assert (await api.get(url, headers=headers)).status_code == 404
    assert (await api.delete(url, headers=headers)).status_code == 404
    async with real_sessions() as db:
        rows = await db.execute(
            select(CreditTransaction.amount, CreditTransaction.lecture_job_id).where(
                CreditTransaction.user_id == committed_user.id
            )
        )
        assert [tuple(row) for row in rows] == [(-15, None)]
        assert (await db.get_one(Lecture, copy.id)).source_lecture_id is None
    assert await _count(real_sessions, LectureJob, LectureJob.id == job_id) == 0
    assert await _count(real_sessions, CurriculumItem, CurriculumItem.id == item.id) == 1

    [(args, options)] = cleanup_queue
    assert args == ("remove_deleted_files", "lecture", str(lecture.id), str(committed_user.id))
    assert options["_defer_by"] == SECOND_PASS_DELAY


async def test_duplicate_keeps_its_images_when_the_original_is_deleted(
    api, headers, real_sessions: Sessions, committed_user: User
):
    lecture_id = uuid.uuid4()
    image = await get_private_storage().upload_bytes(f"lectures/{lecture_id}/visuals/a.png", b"hinh")
    audio = await get_private_storage().upload_bytes(f"lectures/{lecture_id}/audio/a.wav", b"tieng")
    old = {"slide_id": "s1", "slide_number": 1, "title": "Cũ", "image_key": image}
    await _lecture(
        real_sessions,
        committed_user,
        id=lecture_id,
        status=LectureStatus.SLIDES_READY,
        deck_json=_deck(image, audio_key=audio, previous_slide=old),
        deck_previous_json=_deck(image),
    )
    url = f"{API}/lectures/{lecture_id}"
    copy = (await api.post(f"{url}/duplicate", headers=headers)).json()

    assert (await api.delete(url, headers=headers)).status_code == 204

    assert not await _exists(get_private_storage(), image)
    detail = (await api.get(f"{API}/lectures/{copy['id']}", headers=headers)).json()
    [slide] = detail["deck"]["slides"]
    assert await get_private_storage().download_bytes(slide["image_key"]) == b"hinh"
    assert str(lecture_id) not in str(detail["deck"])


@pytest.mark.parametrize("get_store", [get_storage, get_private_storage])
@pytest.mark.parametrize(
    "place", ["deck", "previous_deck", "previous_slide", "audio", "snapshot", "run_input"]
)
async def test_files_used_by_another_lecture_are_kept(
    api, headers, real_sessions: Sessions, committed_user: User, place: str, get_store: Any
):
    lecture = await _lecture(real_sessions, committed_user)
    key = await get_store().upload_bytes(f"lectures/{lecture.id}/visuals/a.png", b"x")
    old = {"slide_id": "s1", "slide_number": 1, "title": "Cũ", "image_key": key}
    fields: dict[str, Any] = {
        "deck": {"deck_json": _deck(key)},
        "previous_deck": {"deck_previous_json": _deck(key)},
        "previous_slide": {"deck_json": _deck(None, previous_slide=old)},
        "audio": {"deck_json": _deck(None, audio_key=key)},
        "snapshot": {},
        "run_input": {},
    }[place]
    other = await _lecture(real_sessions, committed_user, **fields)
    if place == "snapshot":
        await _run(real_sessions, other, deck_snapshot=_deck(key))
    if place == "run_input":
        await _run(real_sessions, other, run_input={"figure_key": key})

    response = await api.delete(f"{API}/lectures/{lecture.id}", headers=headers)

    assert response.status_code == 204
    assert await _exists(get_store(), key)


async def test_video_used_by_another_lecture_is_kept(
    api, headers, real_sessions: Sessions, committed_user: User
):
    lecture = await _lecture(real_sessions, committed_user)
    key = video_file_key(lecture.id, uuid.uuid4())
    await get_private_storage().upload_bytes(key, b"x")
    await _run(real_sessions, await _lecture(real_sessions, committed_user), video_key=key)

    assert (await api.delete(f"{API}/lectures/{lecture.id}", headers=headers)).status_code == 204

    assert await _exists(get_private_storage(), key)


async def test_active_run_blocks_deleting(
    api, headers, real_sessions: Sessions, committed_user: User
):
    lecture = await _lecture(real_sessions, committed_user)
    await _run(real_sessions, lecture, status=LectureJobStatus.QUEUED)
    key = await get_private_storage().upload_bytes(f"lectures/{lecture.id}/visuals/a.png", b"x")

    response = await api.delete(f"{API}/lectures/{lecture.id}", headers=headers)

    assert (response.status_code, response.json()["detail"]["code"]) == (409, "run_active")
    assert await _exists(get_private_storage(), key)


async def test_only_the_owner_can_delete(
    client, db_session: AsyncSession, normal_user: User, admin_user: User
):
    stranger = User(email=f"{uuid.uuid4()}@example.com", hashed_password="x", role=UserRole.USER)
    db_session.add(stranger)
    await db_session.flush()
    lecture = Lecture(user_id=normal_user.id, title="Quang hợp")
    material = LearningMaterial(
        user_id=normal_user.id, filename="a", content_type="a", file_size=1, storage_key="a"
    )
    db_session.add_all([lecture, material])
    await db_session.commit()

    for user in (stranger, admin_user):
        for url in (f"{API}/lectures/{lecture.id}", f"{API}/materials/{material.id}"):
            assert (await client.delete(url, headers=auth_headers(user))).status_code == 404


async def test_broken_storage_still_deletes_and_logs_the_folder(
    api, headers, real_sessions: Sessions, committed_user: User, monkeypatch, caplog
):
    lecture = await _lecture(real_sessions, committed_user)
    video = video_file_key(lecture.id, uuid.uuid4())
    await get_private_storage().upload_bytes(video, b"x")

    async def broken(prefix: str) -> None:
        raise FilesNotDeletedError(f"{prefix}a.png (InternalError)")

    monkeypatch.setattr(get_storage(), "delete_prefix", broken)

    response = await api.delete(f"{API}/lectures/{lecture.id}", headers=headers)

    assert response.status_code == 204
    assert f"lectures/{lecture.id}/a.png" in caplog.text
    # Kho này lỗi thì kho kia vẫn được dọn.
    assert not await _exists(get_private_storage(), video)


async def test_deleting_does_not_give_free_runs_back(
    api, headers, real_sessions: Sessions, committed_user: User
):
    async def left() -> tuple[int, int]:
        async with real_sessions() as db:
            outline = await free_runs_left(db, user_id=committed_user.id, kind=RunKind.OUTLINE)
            narration = await free_runs_left(db, user_id=committed_user.id, kind=RunKind.NARRATION)
        return outline, narration

    full = await left()
    for _ in range(2):
        lecture = await _lecture(real_sessions, committed_user)
        for kind in (RunKind.OUTLINE, RunKind.OUTLINE, RunKind.NARRATION, RunKind.SLIDES):
            await _run(real_sessions, lecture, kind=kind)
        await _run(real_sessions, lecture, kind=RunKind.OUTLINE, status=LectureJobStatus.FAILED)
        used = await left()
        response = await api.delete(f"{API}/lectures/{lecture.id}", headers=headers)
        assert response.status_code == 204
        assert await left() == used

    assert await left() == (full[0] - 4, full[1] - 2)


async def test_runs_from_yesterday_do_not_use_up_today(
    api, headers, real_sessions: Sessions, committed_user: User
):
    yesterday = datetime.now(UTC) - timedelta(days=1)
    async with real_sessions() as db:
        user = await db.get_one(User, committed_user.id)
        user.deleted_outline_runs, user.deleted_narration_runs = 3, 2
        user.deleted_runs_date = yesterday.date()
        await db.commit()
    lecture = await _lecture(real_sessions, committed_user)
    for kind in (RunKind.OUTLINE, RunKind.NARRATION):
        await _run(real_sessions, lecture, kind=kind, created_at=yesterday)
    await _run(real_sessions, lecture, kind=RunKind.OUTLINE)

    response = await api.delete(f"{API}/lectures/{lecture.id}", headers=headers)

    assert response.status_code == 204
    async with real_sessions() as db:
        user = await db.get_one(User, committed_user.id)
        assert (user.deleted_outline_runs, user.deleted_narration_runs) == (1, 0)
        assert user.deleted_runs_date == datetime.now(UTC).date()
        left = await free_runs_left(db, user_id=user.id, kind=RunKind.NARRATION)
        assert left == settings.DAILY_FREE_NARRATION_RUNS


# --- Đua nhau ---


async def test_run_and_delete_at_once_never_both_win(
    api, headers, real_sessions: Sessions, committed_user: User, monkeypatch
):
    class Queue:
        async def enqueue_job(self, *args: object, **options: object) -> None: ...

    async def get_pool() -> Queue:
        return Queue()

    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    lecture = await _lecture(
        real_sessions,
        committed_user,
        status=LectureStatus.OUTLINE_READY,
        outline_json=[{"title": "Mở đầu"}],
    )

    async def start() -> bool:
        async with real_sessions() as db:
            try:
                await runs.start_run(db, lecture_id=lecture.id, kind=RunKind.SLIDES)
            except HTTPException as error:
                assert error.status_code == 404
                return False
        return True

    # Cả hai cùng đứng chờ dòng user rồi mới được thả ra.
    async with real_sessions() as db:
        await db.execute(select(User).where(User.id == committed_user.id).with_for_update())
        tasks = [
            await _waits(api.delete(f"{API}/lectures/{lecture.id}", headers=headers)),
            await _waits(start()),
        ]
    response, started = await asyncio.gather(*tasks)

    assert (response.status_code, started) in [(204, False), (409, True)]
    left = await _count(real_sessions, Lecture, Lecture.id == lecture.id)
    assert left == (1 if started else 0)


async def test_run_being_cancelled_blocks_deleting(
    api, headers, real_sessions: Sessions, committed_user: User
):
    lecture = await _lecture(real_sessions, committed_user)
    job = await _run(real_sessions, lecture, status=LectureJobStatus.CANCELLED)

    async with real_sessions() as db:
        await db.execute(select(LectureJob).where(LectureJob.id == job.id).with_for_update())
        response = await asyncio.wait_for(
            api.delete(f"{API}/lectures/{lecture.id}", headers=headers), 5
        )

    assert (response.status_code, response.json()["detail"]["code"]) == (409, "run_active")
    assert await _count(real_sessions, Lecture, Lecture.id == lecture.id) == 1


@pytest.mark.parametrize("locked", ["original", "copy"])
async def test_lecture_or_copy_being_updated_blocks_deleting(
    api, headers, real_sessions: Sessions, committed_user: User, locked: str
):
    """finish_run giữ dòng bài rồi mới chờ dòng user, nên lệnh xóa không được chờ dòng bài."""
    lecture = await _lecture(real_sessions, committed_user)
    copy = await _lecture(real_sessions, committed_user, source_lecture_id=lecture.id)
    busy_id = lecture.id if locked == "original" else copy.id

    async with real_sessions() as db:
        await db.execute(select(Lecture.id).where(Lecture.id == busy_id).with_for_update())
        response = await asyncio.wait_for(
            api.delete(f"{API}/lectures/{lecture.id}", headers=headers), 5
        )

    assert response.status_code == 409
    assert "bản sao" in response.json()["detail"]["message"]
    async with real_sessions() as db:
        assert await db.get(Lecture, lecture.id) is not None
        assert (await db.get_one(Lecture, copy.id)).source_lecture_id == lecture.id


async def test_second_pass_removes_files_written_after_the_delete(
    api, headers, real_sessions: Sessions, committed_user: User, cleanup_queue: list
):
    lecture = await _lecture(real_sessions, committed_user)
    await api.delete(f"{API}/lectures/{lecture.id}", headers=headers)
    # Worker của lần chạy vừa dừng ghi nốt hình đang vẽ.
    late = await get_private_storage().upload_bytes(f"lectures/{lecture.id}/visuals/muon.png", b"x")

    [((name, *args), options)] = cleanup_queue
    assert name in {function.__qualname__ for function in WorkerSettings.functions}
    assert options["_defer_by"].total_seconds() > VIDEO_RUN_TIMEOUT_SEC
    await remove_deleted_files({}, *args)

    assert not await _exists(get_private_storage(), late)


async def test_second_pass_never_touches_a_lecture_that_exists(
    real_sessions: Sessions, committed_user: User
):
    lecture = await _lecture(real_sessions, committed_user)
    key = await get_private_storage().upload_bytes(f"lectures/{lecture.id}/visuals/a.png", b"x")

    await remove_deleted_files({}, "lecture", str(lecture.id), str(committed_user.id))

    assert await _exists(get_private_storage(), key)


async def test_worker_of_a_deleted_lecture_stops_quietly(
    api, headers, real_sessions: Sessions, committed_user: User, monkeypatch
):
    monkeypatch.setattr(common, "AsyncSessionLocal", real_sessions)
    lecture = await _lecture(real_sessions, committed_user)
    job = await _run(real_sessions, lecture, status=LectureJobStatus.CANCELLED)
    await api.delete(f"{API}/lectures/{lecture.id}", headers=headers)

    async def write(*_: object) -> None:
        raise AssertionError("không được ghi")

    assert await common.finish_run(job.id, write) is False


async def test_original_deleted_while_being_duplicated(
    api, headers, real_sessions: Sessions, committed_user: User, monkeypatch
):
    lecture_id = uuid.uuid4()
    key = await get_private_storage().upload_bytes(f"lectures/{lecture_id}/visuals/a.png", b"x")
    await _lecture(
        real_sessions,
        committed_user,
        id=lecture_id,
        status=LectureStatus.SLIDES_READY,
        deck_json=_deck(key),
    )
    real_copy, copied = duplicate._copy_slides, []

    async def delete_after_copy(deck: Any, new_id: uuid.UUID) -> None:
        await real_copy(deck, new_id)
        copied.append(deck.slides[0].image_key)
        response = await api.delete(f"{API}/lectures/{lecture_id}", headers=headers)
        assert response.status_code == 204

    monkeypatch.setattr(duplicate, "_copy_slides", delete_after_copy)

    response = await api.post(f"{API}/lectures/{lecture_id}/duplicate", headers=headers)

    assert (response.status_code, response.json()["detail"]["code"]) == (409, "version_conflict")
    assert await _count(real_sessions, Lecture, Lecture.user_id == committed_user.id) == 0
    assert not await _exists(get_private_storage(), copied[0])


# --- Xóa học liệu ---


async def test_material_in_use_is_kept_until_the_last_lecture_goes(
    api, headers, real_sessions: Sessions, committed_user: User
):
    material, image = await _material(real_sessions, committed_user)
    lecture = await _lecture(real_sessions, committed_user, material_id=material.id)
    url = f"{API}/materials/{material.id}"

    refused = await api.delete(url, headers=headers)
    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "material_in_use")
    # Xóa bài không đụng tới tài liệu của bài.
    await api.delete(f"{API}/lectures/{lecture.id}", headers=headers)
    assert await _exists(get_private_storage(), material.storage_key)
    assert await _exists(get_private_storage(), image)

    assert (await api.delete(url, headers=headers)).status_code == 204

    assert not await _exists(get_private_storage(), material.storage_key)
    assert not await _exists(get_private_storage(), image)
    for model in (MaterialSection, MaterialImage):
        assert await _count(real_sessions, model, model.material_id == material.id) == 0
    assert (await api.delete(url, headers=headers)).status_code == 404


async def test_slide_keeps_a_material_image_after_the_material_is_deleted(
    api, headers, real_sessions: Sessions, committed_user: User
):
    material, _ = await _material(real_sessions, committed_user)
    async with real_sessions() as db:
        image_id = await db.scalar(
            select(MaterialImage.id).where(MaterialImage.material_id == material.id)
        )
    lecture = await _lecture(
        real_sessions, committed_user, status=LectureStatus.SLIDES_READY, deck_json=_deck(None)
    )
    attached = await api.put(
        f"{API}/lectures/{lecture.id}/slides/s1/image",
        headers=headers,
        data={"material_image_id": str(image_id)},
    )
    assert attached.status_code == 200, attached.text

    response = await api.delete(f"{API}/materials/{material.id}", headers=headers)

    assert response.status_code == 204
    detail = (await api.get(f"{API}/lectures/{lecture.id}", headers=headers)).json()
    key = detail["deck"]["slides"][0]["image_key"]
    assert await get_private_storage().download_bytes(key) == b"hinh"


async def test_old_slide_pointing_straight_at_a_material_image_keeps_it(
    api, headers, real_sessions: Sessions, committed_user: User
):
    material, image = await _material(real_sessions, committed_user)
    await _lecture(real_sessions, committed_user, deck_json=_deck(image))

    response = await api.delete(f"{API}/materials/{material.id}", headers=headers)

    assert response.status_code == 204
    # File gốc nằm chung thư mục nên cũng được giữ: thà thừa một file còn hơn mất hình trên slide.
    assert await _exists(get_private_storage(), image)


async def test_lecture_being_created_blocks_deleting_its_material(
    api, headers, real_sessions: Sessions, committed_user: User
):
    material, image = await _material(real_sessions, committed_user)
    async with real_sessions() as db:
        db.add(Lecture(user_id=committed_user.id, title="Mới", material_id=material.id))
        await db.flush()
        task = await _waits(api.delete(f"{API}/materials/{material.id}", headers=headers))
        await db.commit()

    assert (await task).status_code == 409
    assert await _exists(get_private_storage(), image)


async def test_lecture_cannot_be_created_with_a_material_being_deleted(
    api, headers, real_sessions: Sessions, committed_user: User
):
    material, _ = await _material(real_sessions, committed_user)
    async with real_sessions() as db:
        await db.execute(delete(LearningMaterial).where(LearningMaterial.id == material.id))
        body = {"title": "Mới", "material_id": str(material.id)}
        task = await _waits(api.post(f"{API}/lectures", headers=headers, json=body))
        await db.commit()

    assert (await task).status_code == 404


# --- Chương trình dạy ---


async def test_deleting_a_curriculum_removes_its_source_file(
    api, headers, real_sessions: Sessions, committed_user: User
):
    curriculum_id = uuid.uuid4()
    key = f"curricula/{committed_user.id}/{curriculum_id}/source.txt"
    await get_private_storage().upload_bytes(key, b"x")
    item = CurriculumItem(id=uuid.uuid4(), item_index=0, lesson_title="Bài một")
    curriculum = Curriculum(
        id=curriculum_id,
        user_id=committed_user.id,
        name="Sinh 10",
        status=CurriculumStatus.READY,
        storage_key=key,
        items=[item],
    )
    await _save(real_sessions, curriculum)
    lecture = await _lecture(real_sessions, committed_user, curriculum_item_id=item.id)

    response = await api.delete(f"{API}/curricula/{curriculum_id}", headers=headers)

    assert response.status_code == 204
    assert not await _exists(get_private_storage(), key)
    async with real_sessions() as db:
        assert (await db.get_one(Lecture, lecture.id)).curriculum_item_id is None


async def test_unpaid_curriculum_leaves_no_file(
    api, headers, committed_user: User, monkeypatch: pytest.MonkeyPatch
):
    async def refuse(*_: object) -> None:
        raise HTTPException(status_code=402, detail="Không đủ credit.")

    monkeypatch.setattr(curricula, "_add_and_charge", refuse)

    response = await api.post(
        f"{API}/curricula",
        headers=headers,
        data={"name": "Sinh 10", "pasted_text": "Bài một"},
        files={"unused": ("", b"")},
    )

    assert response.status_code == 402
    folder = Path(settings.LOCAL_PRIVATE_STORAGE_DIR) / f"curricula/{committed_user.id}"
    assert not [path for path in folder.rglob("*") if path.is_file()]
