"""Kho hình dùng lại: bảng visual_elements và trang duyệt hình trong /admin (PR-LIB-02)."""

import html
import re
import uuid
from collections.abc import AsyncGenerator

import httpx
import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.admin.views import AdminAuth, VisualElementAdmin
from app.core.config import settings
from app.core.storage import get_private_storage
from app.domains import VisualElement
from app.domains.auth.models import User
from app.domains.elements.models import ElementKind, ElementStatus
from tests.sample_files import make_image

Sessions = async_sessionmaker[AsyncSession]
PROMPT = "a mitochondrion, clean vector, no text"


def _element(**fields: object) -> VisualElement:
    name = uuid.uuid4().hex[:8]
    return VisualElement(
        **{
            "subject_pack": "natural_sciences",
            "kind": ElementKind.STICKER,
            "concept_key": f"ti the {name}",
            "title": f"Ti thể {name}",
            "prompt_used": PROMPT,
            "storage_key": f"elements/natural_sciences/{uuid.uuid4()}.png",
            "width": 1024,
            "height": 768,
        }
        | fields
    )


def test_kinds_and_statuses_match_the_spec():
    assert [k.value for k in ElementKind] == ["sticker", "character", "scene", "motif"]
    assert [s.value for s in ElementStatus] == ["auto", "verified", "hidden"]


async def test_new_element_defaults(db_session: AsyncSession, normal_user: User):
    element = _element(created_by_id=normal_user.id)
    db_session.add(element)
    await db_session.commit()
    await db_session.refresh(element)

    assert (element.status, element.is_public, element.has_alpha) == (
        ElementStatus.AUTO,
        True,
        False,
    )
    assert (element.usage_count, element.tags, element.embedding) == (0, [], None)
    assert element.created_at.tzinfo and element.updated_at.tzinfo


async def test_element_stays_when_its_creator_is_deleted(
    db_session: AsyncSession, normal_user: User
):
    element = _element(created_by_id=normal_user.id, embedding=[1.0] * settings.EMBEDDING_DIM)
    db_session.add(element)
    await db_session.commit()

    await db_session.execute(delete(User).where(User.id == normal_user.id))
    await db_session.commit()
    await db_session.refresh(element)

    assert element.created_by_id is None
    assert len(element.embedding) == settings.EMBEDDING_DIM


@pytest.fixture
async def saved(
    monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions
) -> AsyncGenerator[list[VisualElement], None]:
    """Đăng nhập /admin và có sẵn ba hình: mới tạo, đã ẩn, và của môn khác."""

    async def allow(*_args: object) -> bool:
        return True

    monkeypatch.setattr(AdminAuth, "authenticate", allow)
    monkeypatch.setattr(VisualElementAdmin, "session_maker", real_sessions)
    elements = [
        _element(usage_count=7),
        _element(status=ElementStatus.HIDDEN),
        _element(subject_pack="languages"),
    ]
    await get_private_storage().upload_bytes(
        elements[0].storage_key, make_image((40, 30)), content_type="image/png"
    )
    async with real_sessions() as db:
        db.add_all(elements)
        await db.commit()
    yield elements
    async with real_sessions() as db:
        await db.execute(
            delete(VisualElement).where(VisualElement.id.in_([e.id for e in elements]))
        )
        await db.commit()


async def _list(client: httpx.AsyncClient, query: str = "") -> str:
    page = await client.get(f"/admin/visual-element/list?sortBy=created_at&sort=desc{query}")
    assert page.status_code == 200
    return html.unescape(page.text)


async def test_admin_list_shows_a_thumbnail_that_opens(client, saved):
    page = await _list(client)
    assert all(e.title in page for e in saved)

    images = [httpx.URL(src) for src in re.findall(r'<img[^>]+src="([^"]+)"', page)]
    opened = [await client.get(url.raw_path.decode()) for url in images]
    assert any(
        r.status_code == 200 and r.headers["content-type"].startswith("image/") for r in opened
    )
    # Câu lệnh vẽ có thể chứa chữ của giáo viên: chỉ xem ở trang chi tiết.
    assert PROMPT not in page


async def test_admin_can_filter_by_subject_and_status(client, saved):
    new, hidden, language = (e.title for e in saved)

    page = await _list(client, "&status=hidden")
    assert hidden in page and new not in page and language not in page
    page = await _list(client, "&subject_pack=languages")
    assert language in page and new not in page and hidden not in page


async def test_admin_can_only_change_what_people_review(client, real_sessions, saved):
    url = f"/admin/visual-element/edit/{saved[0].id}"
    form = await client.get(url)
    assert form.status_code == 200
    for name in ("title", "tags", "status"):
        assert f'name="{name}"' in form.text
    for name in ("embedding", "storage_key", "usage_count", "prompt_used", "created_by"):
        assert f'name="{name}' not in form.text

    options = re.findall(r'<option[^>]*value="([^"]+)"', form.text)
    verified = next(value for value in options if value.lower() == "verified")
    data = {"title": "Cấu tạo ti thể", "tags": '["tế bào"]', "status": verified, "is_public": "y"}
    assert (await client.post(url, data=data | {"save": "Save"})).status_code == 302
    async with real_sessions() as db:
        element = await db.get_one(VisualElement, saved[0].id)
    assert (element.title, element.tags, element.status) == (
        "Cấu tạo ti thể",
        ["tế bào"],
        ElementStatus.VERIFIED,
    )
    assert (element.usage_count, element.prompt_used) == (7, PROMPT)


async def test_admin_hides_instead_of_deleting(client, saved):
    # Xóa dòng ở đây sẽ bỏ lại file trong kho và làm slide mất nguồn gốc hình.
    assert (await client.get("/admin/visual-element/create")).status_code == 403
    response = await client.delete(f"/admin/visual-element/delete?pks={saved[0].id}")
    assert response.status_code == 403
