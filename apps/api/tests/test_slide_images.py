"""Thêm hình vào khung chờ: tạo bằng AI, tải hình, hình trong tài liệu, gỡ hình (PR-PIPE-08)."""

import io
import uuid
from typing import Any

import httpx
import pytest
from fastapi import HTTPException
from PIL import Image, PngImagePlugin
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.storage import get_private_storage
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import routes_lecture, runs, slide_images
from app.domains.lectures.editing import lock_for_edit
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.schemas import ImageRequestItem
from app.domains.materials.models import LearningMaterial, MaterialImage
from app.media import ImageGenService
from app.workers import common
from app.workers.runs import image as image_worker
from tests.sample_files import make_image

Sessions = async_sessionmaker[AsyncSession]
LECTURES = "/api/v1/lectures"
FIGURE = {"kind": "function_graph", "expression": "x^2"}


def _gray_jpeg(size: tuple[int, int]) -> bytes:
    """Ảnh rất nhiều điểm ảnh mà nhẹ: ảnh xám chỉ tốn 1 byte RAM mỗi điểm."""
    buffer = io.BytesIO()
    Image.new("L", size, 128).save(buffer, "JPEG")
    return buffer.getvalue()


class Events:
    """Thay cho Redis."""

    def __init__(self) -> None:
        self.jobs: list[str] = []

    async def enqueue_job(self, name: str, job_id: str, *, _job_id: str) -> None:
        self.jobs.append(name)

    async def publish(self, lecture_id: str, event: str, data: dict) -> None:
        pass


@pytest.fixture(autouse=True)
def events(monkeypatch: pytest.MonkeyPatch) -> Events:
    fake = Events()

    async def get_pool() -> Events:
        return fake

    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    monkeypatch.setattr(runs, "publish_lecture_event", fake.publish)
    monkeypatch.setattr(common, "publish_lecture_event", fake.publish)
    return fake


@pytest.fixture
def sessions(monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions) -> Sessions:
    monkeypatch.setattr(common, "AsyncSessionLocal", real_sessions)
    monkeypatch.setattr(image_worker, "AsyncSessionLocal", real_sessions)
    return real_sessions


def _slide(number: int, **fields: Any) -> dict:
    return {"slide_id": f"s{number}", "slide_number": number, "title": f"Slide {number}"} | fields


def _deck(*slides: dict) -> dict:
    slides = slides or (
        _slide(1, image_prompt="a leaf", image_hint="Chiếc lá"),
        _slide(2, image_hint="Mặt trời"),
        _slide(3),
    )
    return {"deck_title": "Quang hợp", "slides": list(slides)}


async def _lecture(db: AsyncSession, user: User, **fields: Any) -> Lecture:
    fields = {"deck_json": _deck(), "status": LectureStatus.SLIDES_READY} | fields
    lecture = Lecture(user_id=user.id, title="Bài", **fields)
    db.add(lecture)
    await db.commit()
    return lecture


async def _running(db: AsyncSession, lecture: Lecture, *slide_ids: str) -> None:
    db.add(
        LectureJob(
            lecture_id=lecture.id,
            user_id=lecture.user_id,
            kind=RunKind.IMAGE,
            target_slide_ids=list(slide_ids),
        )
    )
    await db.commit()


def _slides(deck: dict) -> dict[str, dict]:
    return {slide["slide_id"]: slide for slide in deck["slides"]}


def _url(lecture: Lecture, slide_id: str = "s1") -> str:
    return f"{LECTURES}/{lecture.id}/slides/{slide_id}/image"


async def _upload(
    client: httpx.AsyncClient, headers: dict, lecture: Lecture, data: bytes, slide_id: str = "s1"
) -> httpx.Response:
    files = {"file": ("anh.png", data, "image/png")}
    return await client.put(_url(lecture, slide_id), headers=headers, files=files)


async def _saved_image(response: httpx.Response, slide_id: str = "s1") -> Image.Image:
    assert response.status_code == 200, response.text
    key = _slides(response.json()["deck"])[slide_id]["image_key"]
    return Image.open(io.BytesIO(await get_private_storage().download_bytes(key)))


# --- POST /images ---


async def test_images_charge_once_and_keep_edited_prompts(
    client, db_session, normal_user, user_headers, events
):
    lecture = await _lecture(db_session, normal_user)
    body = {
        "slides": [
            {"slide_id": "s1", "image_prompt": "a green leaf"},
            {"slide_id": "s2"},
            {"slide_id": "s3", "image_prompt": "  "},
        ]
    }
    lecture_id = lecture.id  # 409 rollback làm lecture hết hạn
    url = f"{LECTURES}/{lecture_id}/images"

    first = await client.post(url, headers=user_headers, json=body)
    second = await client.post(url, headers=user_headers, json=body)

    assert first.status_code == 202, first.text
    assert (first.json()["job"]["kind"], first.json()["job"]["credit_cost"]) == ("image", 6)
    assert second.status_code == 409
    assert events.jobs == ["run_image"]
    await db_session.refresh(normal_user)
    assert normal_user.credit_balance == 24
    job = await db_session.scalar(select(LectureJob).where(LectureJob.lecture_id == lecture_id))
    assert job.target_slide_ids == ["s1", "s2", "s3"]
    assert job.run_input == {"prompts": {"s1": "a green leaf", "s2": "Mặt trời", "s3": "Slide 3"}}


@pytest.mark.parametrize(
    ("slide_ids", "status"),
    [(["s1", "s1"], 422), (["s9"], 404), ([], 422), ([f"s{n}" for n in range(settings.MAX_DECK_SLIDES + 1)], 422)],
)
async def test_images_reject_bad_slide_list(
    client, db_session, normal_user, user_headers, slide_ids, status
):
    lecture = await _lecture(db_session, normal_user)
    body = {"slides": [{"slide_id": slide_id} for slide_id in slide_ids]}

    response = await client.post(f"{LECTURES}/{lecture.id}/images", headers=user_headers, json=body)

    assert response.status_code == status
    await db_session.refresh(normal_user)
    assert normal_user.credit_balance == 30


@pytest.mark.parametrize("layout", ["title", "two_column"])
async def test_layout_without_image_is_rejected_for_free(
    client, db_session, normal_user, user_headers, events, layout
):
    deck = _deck(_slide(1), _slide(2, layout=layout, image_key="lectures/cu.png"))
    lecture = await _lecture(db_session, normal_user, deck_json=deck)
    body = {"slides": [{"slide_id": "s1"}, {"slide_id": "s2"}]}

    created = await client.post(f"{LECTURES}/{lecture.id}/images", headers=user_headers, json=body)
    uploaded = await _upload(client, user_headers, lecture, make_image(), slide_id="s2")
    removed = await client.delete(_url(lecture, "s2"), headers=user_headers)

    assert (created.status_code, uploaded.status_code) == (422, 422)
    assert "đổi bố cục" in created.json()["detail"]
    assert "đổi bố cục" in uploaded.json()["detail"]
    # Hình có từ trước khi đổi bố cục vẫn gỡ được.
    assert removed.status_code == 200, removed.text
    assert _slides(removed.json()["deck"])["s2"]["image_key"] is None
    assert events.jobs == []
    await db_session.refresh(normal_user)
    assert normal_user.credit_balance == 30


# --- PUT image ---


async def test_upload_is_free_and_replaces_figure(client, db_session, normal_user, user_headers):
    deck = _deck(_slide(1, figure=FIGURE, image_source="drawn", image_hint="Đồ thị"))
    lecture = await _lecture(db_session, normal_user, deck_json=deck)

    response = await _upload(client, user_headers, lecture, make_image((3000, 1500)))

    image = await _saved_image(response)
    assert (image.format, image.size) == ("PNG", (2400, 1200))
    slide = _slides(response.json()["deck"])["s1"]
    assert (slide["image_source"], slide["figure"], slide["image_hint"]) == (
        "teacher",
        None,
        "Đồ thị",
    )
    assert slide["image_key"].startswith(f"lectures/{lecture.id}/visuals/s1-")
    assert response.json()["content_version"] == 2
    await db_session.refresh(normal_user)
    assert normal_user.credit_balance == 30


async def test_upload_accepts_64_megapixel_phone_photo(
    client, db_session, normal_user, user_headers
):
    lecture = await _lecture(db_session, normal_user)
    photo = _gray_jpeg((9248, 6936))

    image = await _saved_image(await _upload(client, user_headers, lecture, photo))

    assert (image.format, image.mode, image.size) == ("JPEG", "RGB", (2400, 1800))


@pytest.mark.parametrize("image_format", ["PNG", "WEBP"])
def test_only_jpeg_may_exceed_40_megapixels(image_format: str):
    buffer = io.BytesIO()
    Image.new("L", (8000, 5001), 128).save(buffer, image_format)

    with pytest.raises(HTTPException) as error:
        slide_images.normalize_image(buffer.getvalue())

    assert error.value.status_code == 422
    assert "tối đa 40 triệu" in error.value.detail


def test_palette_png_keeps_transparency():
    source = Image.new("P", (3000, 1500), 1)
    source.putpalette([0, 0, 0, 255, 0, 0])
    png = io.BytesIO()
    source.save(png, "PNG", transparency=1)

    data, extension = slide_images.normalize_image(png.getvalue())

    image = Image.open(io.BytesIO(data))
    assert (extension, image.mode, image.size) == ("png", "RGBA", (2400, 1200))
    assert image.getpixel((0, 0))[3] == 0


async def test_upload_rotates_by_exif_and_drops_metadata(
    client, db_session, normal_user, user_headers
):
    lecture = await _lecture(db_session, normal_user)
    exif = Image.Exif()
    exif[0x0112] = 6  # xoay 90 độ
    exif[0x010F] = "Máy của cô"
    jpeg = io.BytesIO()
    Image.new("RGB", (40, 20), "red").save(jpeg, "JPEG", exif=exif, comment=b"bi mat")

    image = await _saved_image(await _upload(client, user_headers, lecture, jpeg.getvalue()))

    assert (image.format, image.size) == ("JPEG", (20, 40))
    assert not image.getexif()
    assert "comment" not in image.info


async def test_upload_png_drops_metadata_keeps_transparency(
    client, db_session, normal_user, user_headers
):
    lecture = await _lecture(db_session, normal_user)
    exif = Image.Exif()
    exif[0x010F] = "Máy của cô"
    text = PngImagePlugin.PngInfo()
    text.add_text("Author", "Cô Lan")
    png = io.BytesIO()
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(png, "PNG", exif=exif, pnginfo=text)

    image = await _saved_image(await _upload(client, user_headers, lecture, png.getvalue()))

    assert image.mode == "RGBA"
    assert not image.getexif()
    assert "Author" not in image.info


@pytest.mark.parametrize(
    "data",
    [
        b"<html>not an image</html>",
        make_image(image_format="GIF"),
        make_image()[:60],
        _gray_jpeg((9400, 7000)),
        make_image() + b"0" * slide_images.MAX_UPLOAD_BYTES,
    ],
    ids=["fake", "gif", "truncated", "too-many-pixels", "too-many-bytes"],
)
async def test_upload_rejects_bad_files(client, db_session, normal_user, user_headers, data):
    lecture = await _lecture(db_session, normal_user)

    response = await _upload(client, user_headers, lecture, data)

    assert response.status_code == 422, response.text
    await db_session.refresh(lecture)
    assert lecture.content_version == 1


async def test_upload_needs_exactly_one_source(client, db_session, normal_user, user_headers):
    lecture = await _lecture(db_session, normal_user)
    image_id = str(uuid.uuid4())

    both = await client.put(
        _url(lecture),
        headers=user_headers,
        files={"file": ("a.png", make_image(), "image/png")},
        data={"material_image_id": image_id},
    )
    neither = await client.put(
        _url(lecture), headers=user_headers, data={"url": "http://localhost/a.png"}
    )

    assert (both.status_code, neither.status_code) == (422, 422)


async def test_upload_unknown_slide_and_other_owner(
    client, db_session, normal_user, user_headers, admin_headers
):
    lecture = await _lecture(db_session, normal_user)

    missing = await _upload(client, user_headers, lecture, make_image(), slide_id="s9")
    foreign = await _upload(client, admin_headers, lecture, make_image())

    assert (missing.status_code, foreign.status_code) == (404, 404)


async def _material_image(db: AsyncSession, owner: User) -> MaterialImage:
    key = f"materials/{uuid.uuid4()}/hinh.jpg"
    await get_private_storage().upload_bytes(key, make_image(image_format="JPEG"))
    material = LearningMaterial(
        user_id=owner.id, filename="a.pdf", content_type="x", file_size=1, storage_key="x"
    )
    image = MaterialImage(storage_key=key, width=320, height=240)
    material.images = [image]
    db.add(material)
    await db.commit()
    return image


async def test_attach_material_image_copies_file(client, db_session, normal_user, user_headers):
    lecture = await _lecture(db_session, normal_user)
    image = await _material_image(db_session, normal_user)

    response = await client.put(
        _url(lecture), headers=user_headers, data={"material_image_id": str(image.id)}
    )

    assert response.status_code == 200, response.text
    slide = _slides(response.json()["deck"])["s1"]
    assert slide["image_source"] == "material"
    assert slide["image_key"].startswith(f"lectures/{lecture.id}/visuals/s1-")
    assert slide["image_key"].endswith(".jpg")
    copied = await get_private_storage().download_bytes(slide["image_key"])
    assert copied == await get_private_storage().download_bytes(image.storage_key)


async def test_material_image_of_another_user_is_404(
    client, db_session, normal_user, admin_user, user_headers
):
    lecture = await _lecture(db_session, normal_user)
    image = await _material_image(db_session, admin_user)

    response = await client.put(
        _url(lecture), headers=user_headers, data={"material_image_id": str(image.id)}
    )

    assert response.status_code == 404


async def test_material_deleted_while_attaching_its_image_is_404(
    client, db_session, normal_user, user_headers, monkeypatch
):
    lecture = await _lecture(db_session, normal_user)
    image = await _material_image(db_session, normal_user)
    storage = get_private_storage()
    copy_key = storage.copy_key

    async def delete_then_copy(source_key: str, target_key: str) -> str:
        await storage.delete_key(source_key)
        return await copy_key(source_key, target_key)

    monkeypatch.setattr(storage, "copy_key", delete_then_copy)

    response = await client.put(
        _url(lecture), headers=user_headers, data={"material_image_id": str(image.id)}
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Không tìm thấy hình trong tài liệu."


async def test_slide_id_cannot_escape_lecture_folder():
    key = await slide_images.save_slide_image(uuid.uuid4(), "../../x", b"a", "png")

    assert ".." not in key and key.count("/") == 3


# --- DELETE image ---


async def test_remove_image_restores_placeholder(client, db_session, normal_user, user_headers):
    deck = _deck(
        _slide(1, image_key="k1", image_source="ai", image_prompt="a leaf"),
        _slide(2, image_key="k2", image_source="drawn", figure=FIGURE),
        _slide(3),
    )
    lecture = await _lecture(db_session, normal_user, deck_json=deck)

    for slide_id in ("s1", "s2", "s3"):  # s3 không có hình vẫn 200
        response = await client.delete(_url(lecture, slide_id), headers=user_headers)
        assert response.status_code == 200, response.text

    slides = _slides(response.json()["deck"])
    for slide in slides.values():
        assert (slide["image_key"], slide["image_source"], slide["figure"]) == (None, None, None)
    assert (slides["s1"]["image_prompt"], slides["s1"]["image_hint"]) == ("a leaf", None)
    assert slides["s2"]["image_hint"] == "Slide 2"
    assert response.json()["content_version"] == 4


# --- Khóa slide đang chạy ---


async def test_only_target_slides_are_locked(client, db_session, normal_user, user_headers):
    lecture = await _lecture(db_session, normal_user)
    await _running(db_session, lecture, "s1")

    upload = await _upload(client, user_headers, lecture, make_image())
    delete = await client.delete(_url(lecture), headers=user_headers)
    other = await _upload(client, user_headers, lecture, make_image(), slide_id="s2")

    for response in (upload, delete):
        assert response.status_code == 409
        detail = response.json()["detail"]
        assert (detail["code"], detail["slide_ids"]) == ("content_locked", ["s1"])
    assert other.status_code == 200, other.text


# --- Lần chạy image ---


async def _start(sessions: Sessions, user: User, *slide_ids: str) -> tuple[Lecture, LectureJob]:
    async with sessions() as db:
        lecture = await _lecture(db, user)
        items = [ImageRequestItem(slide_id=slide_id) for slide_id in slide_ids]
        job = await slide_images.request_images(db, lecture, items)
    return lecture, job


async def _reload(sessions: Sessions, lecture: Lecture):
    async with sessions() as db:
        saved = await db.get_one(Lecture, lecture.id)
        job = await db.scalar(select(LectureJob).where(LectureJob.lecture_id == lecture.id))
        balance = await db.scalar(select(User.credit_balance).where(User.id == lecture.user_id))
        refunds = (
            await db.execute(
                select(CreditTransaction.idempotency_key, CreditTransaction.amount).where(
                    CreditTransaction.lecture_job_id == job.id, CreditTransaction.amount > 0
                )
            )
        ).all()
    return saved, job, balance, [tuple(row) for row in refunds]


def _fail_prompts(monkeypatch: pytest.MonkeyPatch, *failing: str, broken: bytes | None = None):
    async def generate(self, *, prompt: str, **_options: Any) -> bytes:
        prompt = prompt.split(",")[0]  # phần sau là phong cách của gói môn
        if prompt in failing:
            if broken is not None:
                return broken
            raise RuntimeError("model down")
        return make_image(image_format="JPEG")

    monkeypatch.setattr(ImageGenService, "generate_image", generate)


@pytest.mark.parametrize("broken", [None, b"<html>error</html>"], ids=["raises", "not-image"])
async def test_run_refunds_only_failed_images(sessions, committed_user, monkeypatch, broken):
    lecture, job = await _start(sessions, committed_user, "s1", "s2", "s3")
    _fail_prompts(monkeypatch, "Mặt trời", broken=broken)

    assert await image_worker.run_image({}, str(job.id)) == "completed"

    saved, run, balance, refunds = await _reload(sessions, lecture)
    assert balance == 30 - 4
    assert refunds == [(f"image_failed_refund:{job.id}", 2)]
    assert run.status == LectureJobStatus.COMPLETED
    assert run.error_message == "Không tạo được 1/3 hình. Đã hoàn 2 credit."
    assert saved.content_version == 2
    slides = _slides(saved.deck_json)
    for slide_id, prompt in (("s1", "a leaf"), ("s3", "Slide 3")):
        slide = slides[slide_id]
        assert (slide["image_source"], slide["image_prompt"]) == ("ai", prompt)
        assert slide["image_key"].endswith(".png")
        data = await get_private_storage().download_bytes(slide["image_key"])
        assert Image.open(io.BytesIO(data)).format == "PNG"
    assert slides["s2"]["image_key"] is None

    # Chạy lại job đã xong không hoàn thêm.
    assert await image_worker.run_image({}, str(job.id)) == "skipped"
    assert (await _reload(sessions, lecture))[2] == 26


async def test_stop_after_partial_refund_reports_it(sessions, committed_user, monkeypatch):
    """Bấm Dừng khi lần chạy vừa xong: báo đúng phần đã hoàn cho hình lỗi, không hoàn thêm."""
    lecture, job = await _start(sessions, committed_user, "s1", "s2", "s3")
    _fail_prompts(monkeypatch, "Mặt trời")
    await image_worker.run_image({}, str(job.id))

    async with sessions() as db:
        stopped = await routes_lecture.cancel_lecture_run(job.id, lecture=lecture, db=db)

    assert (stopped.status, stopped.refunded_credits) == (LectureJobStatus.COMPLETED, 2)
    assert (await _reload(sessions, lecture))[2] == 30 - 4


async def test_run_with_all_images_failed_refunds_once(sessions, committed_user, monkeypatch):
    lecture, job = await _start(sessions, committed_user, "s1", "s2")
    _fail_prompts(monkeypatch, "a leaf", "Mặt trời")

    with pytest.raises(RuntimeError):
        await image_worker.run_image({}, str(job.id))

    saved, run, balance, refunds = await _reload(sessions, lecture)
    assert run.status == LectureJobStatus.FAILED
    assert balance == 30
    assert refunds == [(f"job_fail_refund:{job.id}", 4)]
    assert saved.content_version == 1


async def test_run_keeps_edits_made_while_drawing(sessions, committed_user, monkeypatch):
    lecture, job = await _start(sessions, committed_user, "s1")

    async def generate(self, *, prompt: str, **_options: Any) -> bytes:
        prompt = prompt.split(",")[0]  # phần sau là phong cách của gói môn
        async with sessions() as db:
            locked = await lock_for_edit(db, lecture.id, content_version=None)
            deck = _deck(*locked.deck_json["slides"])
            deck["slides"][1] = deck["slides"][1] | {"title": "Đã sửa"}
            locked.deck_json = deck
            await db.commit()
        return make_image()

    monkeypatch.setattr(ImageGenService, "generate_image", generate)

    await image_worker.run_image({}, str(job.id))

    slides = _slides((await _reload(sessions, lecture))[0].deck_json)
    assert slides["s2"]["title"] == "Đã sửa"
    assert slides["s1"]["image_source"] == "ai"
