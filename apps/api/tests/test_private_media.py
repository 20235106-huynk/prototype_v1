"""Hình trong bài và lời đọc nằm ở kho riêng tư, mở bằng URL có hạn (PR-PIPE-15)."""

import uuid
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.storage import S3StorageProvider, StorageProvider, get_private_storage, get_storage
from app.domains.auth.models import User
from app.domains.lectures.models import Lecture, LectureStatus
from app.domains.lectures.source import narration_source_hash
from app.domains.materials.models import LearningMaterial, MaterialImage
from app.media import SlideDeckSpec, slide_urls
from tests.conftest import signed_key
from tests.sample_files import make_image

API = "/api/v1"


async def _lecture(db: AsyncSession, user: User, **slide: Any) -> Lecture:
    fields = {"slide_id": "s1", "slide_number": 1, "title": "Ý 1"} | slide
    deck = SlideDeckSpec.model_validate({"deck_title": "Quang hợp", "slides": [fields]})
    if deck.slides[0].narration_script:
        deck.slides[0].narration_source_hash = narration_source_hash(deck.slides[0])
    lecture = Lecture(
        user_id=user.id,
        title="Quang hợp",
        deck_json=deck.model_dump(mode="json"),
        status=LectureStatus.SLIDES_READY,
    )
    db.add(lecture)
    await db.commit()
    return lecture


async def _is_only_private(key: str) -> bool:
    with pytest.raises(FileNotFoundError):
        await get_storage().download_bytes(key)
    return bool(await get_private_storage().download_bytes(key))


async def test_slide_image_is_private_and_opens_with_the_signed_url(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user)

    response = await client.put(
        f"{API}/lectures/{lecture.id}/slides/s1/image",
        headers=user_headers,
        files={"file": ("anh.png", make_image(), "image/png")},
    )

    assert response.status_code == 200, response.text
    [slide] = response.json()["deck"]["slides"]
    assert signed_key(slide["image_url"]) == slide["image_key"]
    assert await _is_only_private(slide["image_key"])
    # Thẻ <img> không gửi kèm token đăng nhập.
    opened = await client.get(slide["image_url"])
    assert (opened.status_code, opened.headers["content-type"]) == (200, "image/png")
    assert (await client.get(f"/storage/{slide['image_key']}")).status_code == 404
    await db_session.refresh(lecture)
    assert lecture.deck_json["slides"][0]["image_url"] is None


async def test_image_link_stops_working_when_it_expires(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    monkeypatch: pytest.MonkeyPatch,
):
    key = await get_private_storage().upload_bytes(f"lectures/{uuid.uuid4()}/visuals/a.png", b"x")
    lecture = await _lecture(db_session, normal_user, image_key=key)
    url = f"{API}/lectures/{lecture.id}"
    db_session.expunge_all()  # để API tự nạp lại bài kèm jobs, như một request thật
    monkeypatch.setattr(settings, "SIGNED_URL_EXPIRE_SECONDS", -1)
    [old] = (await client.get(url, headers=user_headers)).json()["deck"]["slides"]
    monkeypatch.setattr(settings, "SIGNED_URL_EXPIRE_SECONDS", 60)
    [new] = (await client.get(url, headers=user_headers)).json()["deck"]["slides"]

    assert (await client.get(old["image_url"])).status_code == 403
    assert (await client.get(new["image_url"])).content == b"x"


async def test_narration_preview_is_private(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user, narration_script="Một")
    url = f"{API}/lectures/{lecture.id}/narration/preview"

    # Lần hai lấy lại đoạn đã lưu.
    for _ in range(2):
        response = await client.post(url, headers=user_headers, json={"slide_id": "s1"})
        assert response.status_code == 200, response.text
        audio_url = response.json()["audio_url"]
        assert signed_key(audio_url).startswith(f"lectures/{lecture.id}/audio/")
        assert await _is_only_private(signed_key(audio_url))
        assert (await client.get(audio_url)).status_code == 200


async def test_material_images_are_signed(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    folder = f"materials/{normal_user.id}/{uuid.uuid4()}/images"
    keys = [await get_private_storage().upload_bytes(f"{folder}/{n}.png", b"x") for n in "ab"]
    material = LearningMaterial(
        user_id=normal_user.id, filename="a.pdf", content_type="x", file_size=1, storage_key="x"
    )
    material.images = [MaterialImage(storage_key=key, width=1, height=1) for key in keys]
    db_session.add(material)
    await db_session.commit()

    response = await client.get(f"{API}/materials/{material.id}/images", headers=user_headers)

    assert response.status_code == 200, response.text
    assert [signed_key(image["image_url"]) for image in response.json()] == keys


# --- Ký cả lô ---


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Các client S3 đã mở. Mở client tốn vài chục mili giây nên không mở cho từng hình."""
    clients: list[str] = []
    monkeypatch.setattr(settings, "S3_ENDPOINT_URL", "http://minio:9000")
    monkeypatch.setattr(settings, "S3_PUBLIC_ENDPOINT_URL", "http://localhost:9000")
    create = S3StorageProvider(private=True)._session.__class__.client

    def client(self: Any, *args: Any, **kwargs: Any) -> Any:
        clients.append(kwargs["endpoint_url"])
        return create(self, *args, **kwargs)

    monkeypatch.setattr(S3StorageProvider(private=True)._session.__class__, "client", client)
    return clients


async def test_s3_signs_many_keys_with_one_client(opened: list[str]):
    storage = S3StorageProvider(private=True)
    keys = [f"lectures/1/visuals/{n}.png" for n in range(40)]

    urls = await storage.get_signed_urls(keys)

    assert opened == ["http://localhost:9000"]
    assert list(urls) == keys
    for key, url in urls.items():
        parts = urlsplit(url)
        assert (parts.netloc, parts.path) == ("localhost:9000", f"/lecture-private/{key}")
        query = parse_qs(parts.query)
        assert query["X-Amz-Expires"] == [str(settings.SIGNED_URL_EXPIRE_SECONDS)]
        assert query["X-Amz-Signature"]


async def test_s3_opens_no_client_without_keys(opened: list[str]):
    assert await S3StorageProvider(private=True).get_signed_urls([]) == {}
    assert opened == []


async def test_deck_is_signed_in_one_go(opened: list[str], monkeypatch: pytest.MonkeyPatch):
    storage: StorageProvider = S3StorageProvider(private=True)
    monkeypatch.setattr(slide_urls, "get_private_storage", lambda: storage)
    slides = [
        {
            "slide_id": f"s{n}",
            "slide_number": n,
            "title": "Ý",
            "image_key": f"lectures/1/visuals/{n}.png",
            "audio_key": f"lectures/1/audio/{n}.wav",
        }
        for n in range(1, 21)
    ]
    slides.append({"slide_id": "s21", "slide_number": 21, "title": "Không có hình"})
    deck = SlideDeckSpec.model_validate({"deck_title": "Bộ", "slides": slides})

    await slide_urls.fill_media_urls(deck)

    assert len(opened) == 1
    for slide in deck.slides[:-1]:
        assert urlsplit(slide.image_url).path == f"/lecture-private/{slide.image_key}"
        assert urlsplit(slide.audio_url).path == f"/lecture-private/{slide.audio_key}"
    assert (deck.slides[-1].image_url, deck.slides[-1].audio_url) == (None, None)
