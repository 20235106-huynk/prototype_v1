"""API kho hình: tìm, gắn vào slide, Admin duyệt (PR-LIB-05)."""

import uuid

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import embeddings
from app.core.config import settings
from app.core.storage import get_private_storage
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.elements.models import ElementKind, ElementStatus, VisualElement
from app.domains.elements.service import concept_key_of
from app.domains.lectures.models import Lecture
from tests.conftest import signed_key
from tests.sample_files import make_image

ELEMENTS = "/api/v1/elements"
PACK = "natural_sciences"


async def _add(db: AsyncSession, title: str, **fields: object) -> VisualElement:
    key = f"elements/{PACK}/{uuid.uuid4()}.png"
    await get_private_storage().upload_bytes(key, make_image(), content_type="image/png")
    element = VisualElement(
        **{
            "subject_pack": PACK,
            "kind": ElementKind.SCENE,
            "concept_key": concept_key_of(title),
            "title": title,
            "prompt_used": "lời nhắc riêng của giáo viên",
            "storage_key": key,
            "width": 320,
            "height": 240,
            "usage_count": 1,
        }
        | fields
    )
    db.add(element)
    await db.commit()
    return element


async def _titles(client: httpx.AsyncClient, headers: dict, **params: object) -> list[str]:
    response = await client.get(ELEMENTS, headers=headers, params=params)
    assert response.status_code == 200, response.text
    return [item["title"] for item in response.json()["items"]]


async def test_list_needs_login(client: httpx.AsyncClient):
    assert (await client.get(ELEMENTS)).status_code == 401


async def test_list_hides_prompt_creator_and_hidden_images(
    client, db_session, normal_user: User, user_headers
):
    shown = await _add(db_session, "Ti thể", tags=["tế bào"], created_by_id=normal_user.id)
    await _add(db_session, "Hình xấu", status=ElementStatus.HIDDEN)
    await _add(db_session, "Hình riêng", is_public=False)

    response = await client.get(ELEMENTS, headers=user_headers)

    assert response.json()["total"] == 1
    [item] = response.json()["items"]
    assert signed_key(item.pop("image_url")) == shown.storage_key
    assert item == {
        "id": str(shown.id),
        "title": "Ti thể",
        "kind": "scene",
        "subject_pack": PACK,
        "tags": ["tế bào"],
        "status": "auto",
        "has_alpha": False,
        "width": 320,
        "height": 240,
        "usage_count": 1,
    }


async def test_filter_by_subject_and_kind(client, db_session, user_headers):
    await _add(db_session, "Của môn")
    await _add(db_session, "Dùng chung", subject_pack="shared", kind=ElementKind.STICKER)
    await _add(db_session, "Môn khác", subject_pack="languages")

    assert set(await _titles(client, user_headers, subject_pack=PACK)) == {"Của môn", "Dùng chung"}
    assert await _titles(client, user_headers, subject_pack=PACK, kind="sticker") == ["Dùng chung"]
    bad = await client.get(ELEMENTS, headers=user_headers, params={"kind": "video"})
    assert bad.status_code == 422


async def test_reviewed_then_most_used_come_first(client, db_session, user_headers):
    await _add(db_session, "Ít dùng", usage_count=2)
    await _add(db_session, "Hay dùng", usage_count=9)
    await _add(db_session, "Đã duyệt", status=ElementStatus.VERIFIED)
    assert await _titles(client, user_headers) == ["Đã duyệt", "Hay dùng", "Ít dùng"]


async def test_search_by_word_in_title_or_tags(client, db_session, user_headers):
    await _add(db_session, "Cấu tạo ti thể")
    await _add(db_session, "Bào quan", tags=["Ti thể", "tế bào"])
    await _add(db_session, "Lá cây 100%")

    assert set(await _titles(client, user_headers, q=" TI  thể ")) == {"Cấu tạo ti thể", "Bào quan"}
    # % và _ là chữ thường, không phải ký tự đại diện.
    assert await _titles(client, user_headers, q="100%") == ["Lá cây 100%"]
    assert await _titles(client, user_headers, q="_") == []
    assert len(await _titles(client, user_headers, q="   ")) == 3


async def test_search_by_meaning_comes_after_word_matches(
    client, db_session, user_headers, monkeypatch
):
    def vector(x: float, y: float) -> list[float]:
        return [x, y] + [0.0] * (settings.EMBEDDING_DIM - 2)

    async def embed_text(text: str) -> list[float]:
        return vector(1, 0)

    monkeypatch.setattr(embeddings, "embed_text", embed_text)
    await _add(db_session, "Bào quan hô hấp", embedding=vector(0.95, 0.31), usage_count=50)
    await _add(db_session, "Mitochondria", embedding=vector(0, 1))
    await _add(db_session, "Núi lửa", embedding=vector(0, 1))
    assert await _titles(client, user_headers, q="mitochondria") == ["Mitochondria", "Bào quan hô hấp"]


async def test_pages_are_small(client, db_session, user_headers):
    for number in range(5):
        await _add(db_session, f"Hình {number}")
    pages = [await _titles(client, user_headers, limit=2, offset=offset) for offset in (0, 2, 4)]
    assert [len(page) for page in pages] == [2, 2, 1]
    assert len({title for page in pages for title in page}) == 5
    for params in ({"limit": 51}, {"limit": 0}, {"offset": -1}):
        response = await client.get(ELEMENTS, headers=user_headers, params=params)
        assert response.status_code == 422


# --- Gắn vào slide ---


async def _lecture(db: AsyncSession, user: User, **slide: object) -> Lecture:
    slide = {"slide_id": "s1", "slide_number": 1, "title": "Ti thể"} | slide
    lecture = Lecture(
        user_id=user.id, title="Bài", deck_json={"deck_title": "Bài", "slides": [slide]}
    )
    db.add(lecture)
    await db.commit()
    return lecture


async def _attach(client: httpx.AsyncClient, headers: dict, lecture: Lecture, element_id: object):
    url = f"/api/v1/lectures/{lecture.id}/slides/s1/image"
    # Form nhiều phần như web gửi, dù không có file.
    return await client.put(url, headers=headers, files={"element_id": (None, str(element_id))})


async def test_library_image_is_free(client, db_session, normal_user, user_headers):
    element = await _add(db_session, "Ti thể")
    lecture = await _lecture(db_session, normal_user)

    response = await _attach(client, user_headers, lecture, element.id)

    assert response.status_code == 200, response.text
    [slide] = response.json()["deck"]["slides"]
    assert (slide["visual_element_id"], slide["image_source"]) == (str(element.id), "ai")
    assert slide["image_key"].startswith(f"lectures/{lecture.id}/visuals/")
    data = await get_private_storage().download_bytes(slide["image_key"])
    assert data == await get_private_storage().download_bytes(element.storage_key)
    assert response.json()["content_version"] == 2
    await db_session.refresh(element)
    await db_session.refresh(normal_user)
    assert (element.usage_count, normal_user.credit_balance) == (2, 30)
    assert await db_session.scalar(select(func.count()).select_from(CreditTransaction)) == 0


@pytest.mark.parametrize("fields", [{"status": ElementStatus.HIDDEN}, {"is_public": False}, None])
async def test_missing_or_hidden_image_cannot_be_attached(
    client, db_session, normal_user, user_headers, fields
):
    element_id = uuid.uuid4() if fields is None else (await _add(db_session, "A", **fields)).id
    lecture = await _lecture(db_session, normal_user)
    assert (await _attach(client, user_headers, lecture, element_id)).status_code == 404


async def test_layout_without_image_is_rejected(client, db_session, normal_user, user_headers):
    element = await _add(db_session, "Ti thể")
    lecture = await _lecture(db_session, normal_user, layout="title")
    assert (await _attach(client, user_headers, lecture, element.id)).status_code == 422
    await db_session.refresh(element)
    assert element.usage_count == 1


async def test_only_one_image_source_at_a_time(client, db_session, normal_user, user_headers):
    lecture = await _lecture(db_session, normal_user)
    files = {"file": ("a.png", make_image(), "image/png"), "element_id": (None, str(uuid.uuid4()))}
    url = f"/api/v1/lectures/{lecture.id}/slides/s1/image"
    assert (await client.put(url, headers=user_headers, files=files)).status_code == 422


# --- Admin ---


async def test_only_admin_can_review(client, db_session, user_headers, admin_headers):
    element = await _add(db_session, "Ti thể")
    url = f"/api/v1/admin/elements/{element.id}"

    denied = await client.patch(url, headers=user_headers, json={"status": "hidden"})
    verified = await client.patch(
        url, headers=admin_headers, json={"status": "verified", "title": " Ty thể ", "tags": ["a"]}
    )

    assert denied.status_code == 403
    assert verified.status_code == 200, verified.text
    body = verified.json()
    assert (body["status"], body["title"], body["tags"]) == ("verified", "Ty thể", ["a"])
    # Đổi tên hiển thị không đổi khái niệm dùng để tìm lại hình.
    await db_session.refresh(element)
    assert element.concept_key == "ti thể"

    hidden = await client.patch(url, headers=admin_headers, json={"status": "hidden"})
    assert (hidden.status_code, hidden.json()["title"]) == (200, "Ty thể")
    assert await _titles(client, user_headers) == []


@pytest.mark.parametrize(
    "body",
    [{"status": "deleted"}, {"title": "  "}, {"title": "x" * 201}, {"title": None}, {"tags": ["x"] * 21}],
)
async def test_bad_review_is_rejected(client, db_session, admin_headers, body):
    element = await _add(db_session, "Ti thể")
    url = f"/api/v1/admin/elements/{element.id}"
    assert (await client.patch(url, headers=admin_headers, json=body)).status_code == 422


async def test_reviewing_a_missing_image_is_404(client, admin_headers):
    url = f"/api/v1/admin/elements/{uuid.uuid4()}"
    assert (await client.patch(url, headers=admin_headers, json={"status": "auto"})).status_code == 404
