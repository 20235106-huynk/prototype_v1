"""Link chia sẻ video và kho riêng tư (PR-FLOW-08)."""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings
from app.core.security import create_access_token, create_file_token
from app.core.storage import (
    LocalStorageProvider,
    S3StorageProvider,
    get_private_storage,
    get_storage,
)
from app.domains.auth.models import User
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.video_files import video_file_key
from app.domains.materials.models import LearningMaterial
from tests.conftest import auth_headers

API = "/api/v1"
CHAPTERS = [{"title": "Mở đầu", "start_sec": 0.0}, {"title": "Pha sáng", "start_sec": 12.5}]


async def _lecture(db: AsyncSession, user: User) -> Lecture:
    lecture = Lecture(
        user_id=user.id,
        title="Quang hợp",
        teaching_goals="mục tiêu riêng",
        status=LectureStatus.SLIDES_READY,
        deck_json={
            "deck_title": "Quang hợp",
            "slides": [
                {
                    "slide_id": "s1",
                    "slide_number": 1,
                    "title": "Mở đầu",
                    "bullets": ["chữ trên slide"],
                    "speaker_notes": "ghi chú riêng",
                }
            ],
        },
    )
    db.add(lecture)
    await db.commit()
    return lecture


async def _video(
    db: AsyncSession,
    lecture: Lecture,
    data: bytes,
    *,
    status: LectureJobStatus = LectureJobStatus.COMPLETED,
    age_minutes: int = 0,
) -> LectureJob:
    job_id = uuid.uuid4()
    job = LectureJob(
        id=job_id,
        lecture_id=lecture.id,
        user_id=lecture.user_id,
        kind=RunKind.VIDEO,
        status=status,
        video_key=await get_private_storage().upload_bytes(
            video_file_key(lecture.id, job_id), data
        ),
        video_chapters=CHAPTERS,
        created_at=datetime.now(UTC) - timedelta(minutes=age_minutes),
    )
    db.add(job)
    await db.commit()
    db.expunge_all()  # để API tự nạp lại bài kèm jobs, như một request thật
    return job


async def _enable(client: httpx.AsyncClient, lecture: Lecture, headers: dict) -> str:
    response = await client.put(f"{API}/lectures/{lecture.id}/share", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["url"] == f"/s/{body['share_token']}"
    return body["share_token"]


async def test_student_sees_only_title_chapters_and_video(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user)
    job = await _video(db_session, lecture, b"0123456789")
    token = await _enable(client, lecture, user_headers)

    response = await client.get(f"{API}/share/{token}")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body == {"title": "Quang hợp", "video_url": body["video_url"], "chapters": CHAPTERS}
    # Vé trong URL chỉ mã hóa base64 nên phải xem cả khóa file bên trong.
    for text in (response.text, job.video_key):
        for hidden in (normal_user.email, normal_user.id, lecture.id, job.id, "riêng", "chữ trên"):
            assert str(hidden) not in text

    # Trình duyệt tua video bằng Range.
    video = await client.get(body["video_url"], headers={"Range": "bytes=2-4"})
    assert (video.status_code, video.content) == (206, b"234")
    assert video.headers["content-type"] == "video/mp4"


async def test_link_dies_when_disabled_and_changes_when_enabled_again(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user)
    await _video(db_session, lecture, b"mp4")
    first = await _enable(client, lecture, user_headers)
    assert await _enable(client, lecture, user_headers) == first  # bấm lại không làm hỏng link
    assert len(first) >= 43

    disabled = await client.delete(f"{API}/lectures/{lecture.id}/share", headers=user_headers)
    assert disabled.status_code == 204
    assert (await client.get(f"{API}/share/{first}")).status_code == 404

    second = await _enable(client, lecture, user_headers)
    assert second != first
    assert (await client.get(f"{API}/share/{first}")).status_code == 404
    assert (await client.get(f"{API}/share/{second}")).status_code == 200


async def test_link_opens_the_latest_finished_video(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user)
    await _video(db_session, lecture, b"old", age_minutes=20)
    token = await _enable(client, lecture, user_headers)
    await _video(db_session, lecture, b"new", age_minutes=10)
    await _video(db_session, lecture, b"broken", status=LectureJobStatus.FAILED)

    shared = (await client.get(f"{API}/share/{token}")).json()

    assert (await client.get(shared["video_url"])).content == b"new"


async def test_only_the_owner_can_share_and_a_video_is_required(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    admin_user: User,
    user_headers: dict,
):
    lecture = await _lecture(db_session, normal_user)
    db_session.expunge_all()
    url = f"{API}/lectures/{lecture.id}/share"

    early = await client.put(url, headers=user_headers)
    assert (early.status_code, early.json()["detail"]["code"]) == (409, "not_ready")
    for method in ("PUT", "DELETE"):
        other = await client.request(method, url, headers=auth_headers(admin_user))
        assert other.status_code == 404


async def test_a_class_on_one_wifi_is_not_blocked(client: httpx.AsyncClient):
    codes = [(await client.get(f"{API}/share/khong-co")).status_code for _ in range(301)]

    assert codes == [404] * 300 + [429]


async def test_web_can_read_how_long_to_wait(client: httpx.AsyncClient):
    # Web và API khác origin: CORS không mở header thì trang học sinh không đọc được Retry-After.
    response = await client.get(
        f"{API}/share/khong-co", headers={"Origin": settings.CORS_ORIGINS[0]}
    )

    assert "Retry-After" in response.headers["access-control-expose-headers"]


async def test_private_file_needs_a_valid_ticket(
    client: httpx.AsyncClient,
    normal_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    storage = get_private_storage()
    key = await storage.upload_bytes("videos/a/b.mp4", b"mp4")
    url = await storage.get_signed_url(key)

    assert (await client.get(url)).status_code == 200
    assert (await client.get(f"/storage/{key}")).status_code == 404
    with pytest.raises(ValueError, match="URL có hạn"):
        storage.get_public_url(key)

    # Vé đăng nhập không dùng thay vé mở file được, và ngược lại.
    login = create_access_token(subject=str(normal_user.id), role="user")
    assert (await client.get(f"{API}/files/{login}")).status_code == 403
    ticket = url.rpartition("/")[2]
    me = await client.get(f"{API}/lectures", headers={"Authorization": f"Bearer {ticket}"})
    assert me.status_code == 401

    monkeypatch.setattr(settings, "SIGNED_URL_EXPIRE_SECONDS", -1)
    assert (await client.get(await storage.get_signed_url(key))).status_code == 403


async def test_tampered_ticket_is_rejected(client: httpx.AsyncClient):
    storage = get_private_storage()
    await storage.upload_bytes("videos/a/other.mp4", b"other")
    key = await storage.upload_bytes("videos/a/b.mp4", b"mp4")
    base, _, ticket = (await storage.get_signed_url(key)).rpartition("/")
    header, payload, signature = ticket.split(".")
    wrong_signature = ("B" if signature[0] == "A" else "A") + signature[1:]
    other_key = create_file_token("videos/a/other.mp4").split(".")[1]

    assert (await client.get(f"{base}/{ticket}")).status_code == 200
    for bad in (f"{header}.{payload}.{wrong_signature}", f"{header}.{other_key}.{signature}"):
        assert (await client.get(f"{base}/{bad}")).status_code == 403


async def test_uploaded_material_is_private(
    client: httpx.AsyncClient, db_session: AsyncSession, user_headers: dict
):
    data = "# Lực\n\nLực gây ra gia tốc.".encode()
    response = await client.post(
        f"{API}/materials/upload",
        headers=user_headers,
        files={"file": ("bai.md", data, "text/markdown")},
    )
    material = await db_session.get_one(LearningMaterial, uuid.UUID(response.json()["id"]))

    assert await get_private_storage().download_bytes(material.storage_key) == data
    assert (await client.get(f"/storage/{material.storage_key}")).status_code == 404
    with pytest.raises(FileNotFoundError):
        await get_storage().download_bytes(material.storage_key)


async def test_s3_urls_are_signed_for_whoever_opens_them(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "S3_ENDPOINT_URL", "http://minio:9000")
    monkeypatch.setattr(settings, "S3_PUBLIC_ENDPOINT_URL", "http://localhost:9000")
    storage = S3StorageProvider(private=True)

    browser = urlsplit(await storage.get_signed_url("videos/a/b.mp4"))
    renderer = urlsplit(await storage.get_internal_url("videos/a/b.mp4"))

    assert (browser.netloc, renderer.netloc) == ("localhost:9000", "minio:9000")
    assert browser.path == renderer.path == "/lecture-private/videos/a/b.mp4"
    query = parse_qs(browser.query)
    assert query["X-Amz-Expires"] == [str(settings.SIGNED_URL_EXPIRE_SECONDS)]
    assert query["X-Amz-Signature"]

    # Để trống (như R2) thì ký theo địa chỉ S3 chung.
    monkeypatch.setattr(settings, "S3_PUBLIC_ENDPOINT_URL", "")
    assert urlsplit(await storage.get_signed_url("a")).netloc == "minio:9000"


def test_private_folder_must_be_outside_the_public_one(monkeypatch: pytest.MonkeyPatch):
    inside = f"{settings.LOCAL_STORAGE_DIR}/private"
    monkeypatch.setattr(settings, "LOCAL_PRIVATE_STORAGE_DIR", inside)

    with pytest.raises(ValueError, match="nằm ngoài"):
        LocalStorageProvider(private=True)


def test_private_bucket_must_differ_from_the_public_one():
    same = {"S3_BUCKET_NAME": "mot-kho", "S3_PRIVATE_BUCKET_NAME": "mot-kho"}

    with pytest.raises(ValueError, match="S3_PRIVATE_BUCKET_NAME phải khác") as error:
        Settings(_env_file=None, STORAGE_BACKEND="s3", SECRET_KEY="khoa-bi-mat", **same)
    # Pydantic cắt ngắn giá trị dài, nên tìm nhãn "input_value" thay vì tìm cả khóa.
    assert "input_value" not in str(error.value)

    # Lưu file trên đĩa thì không dùng tới tên bucket.
    Settings(_env_file=None, STORAGE_BACKEND="local", **same)


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/share/bi-mat",
        "/api/v1/files/bi-mat?x=1",
        "/api/v1/lectures/1/stream?token=bi-mat",
        "/api/v1/lectures/1/stream?x=1&token=bi-mat&y=2",
    ],
)
def test_access_log_hides_tokens(path: str):
    # Cùng dạng bản ghi mà uvicorn tạo cho mỗi request.
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        '%s - "%s %s HTTP/%s" %d',
        ("1.2.3.4:5", "GET", path, "1.1", 200),
        None,
    )

    # Dùng đúng logger của uvicorn, để biết main.py đã gắn bộ lọc.
    assert logging.getLogger("uvicorn.access").filter(record)
    assert "bi-mat" not in record.getMessage()
    assert "1.2.3.4:5" in record.getMessage()
