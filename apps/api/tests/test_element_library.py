"""Trọn vòng của kho hình: vẽ một lần, bài sau dùng lại, Admin ẩn thì thôi dùng (PR-LIB-07)."""

from collections.abc import AsyncGenerator
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from app.core.database import get_db
from app.core.security import hash_password
from app.domains.auth.models import User, UserRole
from app.domains.credits.models import CreditTransaction
from app.domains.elements.models import VisualElement
from app.domains.lectures.models import Lecture
from app.domains.lectures.source_images import LAYOUTS_WITHOUT_IMAGE
from app.main import app
from app.media import ImageGenService
from app.workers.runs import image as image_worker
from tests.conftest import auth_headers
from tests.test_outline_flow import (  # noqa: F401 (events, sessions là fixture)
    Events,
    Sessions,
    _committed_lecture,
    events,
    sessions,
)
from tests.test_slides_run import OUTLINE, _run, worker  # noqa: F401

API = "/api/v1"


@pytest.fixture
def drawn(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Lời nhắc của mỗi lần gọi model vẽ hình."""
    prompts: list[str] = []
    original = ImageGenService.generate_image

    async def generate(self: ImageGenService, *, prompt: str, **options: Any) -> bytes:
        prompts.append(prompt)
        return await original(self, prompt=prompt, **options)

    monkeypatch.setattr(ImageGenService, "generate_image", generate)
    return prompts


@pytest.fixture
async def api(
    worker: Sessions, events: Events, monkeypatch: pytest.MonkeyPatch  # noqa: F811
) -> AsyncGenerator[httpx.AsyncClient, None]:
    """API và worker cùng ghi vào một database thật."""
    monkeypatch.setattr(image_worker, "AsyncSessionLocal", worker)

    async def real_db() -> AsyncGenerator[Any, None]:
        async with worker() as db:
            yield db

    app.dependency_overrides[get_db] = real_db
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            yield http
    finally:
        app.dependency_overrides.pop(get_db)


@pytest.fixture
async def admin(worker: Sessions) -> AsyncGenerator[User, None]:  # noqa: F811
    user = User(
        email="kho-hinh-admin@example.com",
        hashed_password=hash_password("test-only-password"),
        role=UserRole.ADMIN,
        credit_balance=0,
    )
    async with worker() as db:
        db.add(user)
        await db.commit()
    yield user
    async with worker() as db:
        await db.delete(await db.get_one(User, user.id))
        await db.commit()


async def _write_slides(sessions: Sessions, user: User) -> Lecture:  # noqa: F811
    """Một bài mới, soạn xong slide. Bài nào cũng cùng dàn ý nên cùng khái niệm."""
    lecture = await _committed_lecture(
        sessions, user, outline_json=OUTLINE, include_images=True, subject_pack="general"
    )
    assert await _run(sessions, lecture) == "completed"
    async with sessions() as db:
        return await db.get_one(Lecture, lecture.id)


def _slides_named(lecture: Lecture, hint: str) -> list[dict]:
    return [s for s in lecture.deck_json["slides"] if s["image_hint"] == hint]


async def _element(sessions: Sessions, user: User) -> VisualElement:  # noqa: F811
    async with sessions() as db:
        query = select(VisualElement).where(VisualElement.created_by_id == user.id)
        return (await db.scalars(query)).one()


async def _spent(sessions: Sessions, user: User) -> list[int]:  # noqa: F811
    async with sessions() as db:
        query = (
            select(CreditTransaction.amount)
            .where(CreditTransaction.user_id == user.id)
            .order_by(CreditTransaction.created_at)
        )
        return list((await db.scalars(query)).all())


async def test_image_is_drawn_once_reused_and_hidden(
    api: httpx.AsyncClient,
    worker: Sessions,  # noqa: F811
    committed_user: User,
    admin: User,
    drawn: list[str],
):
    headers = auth_headers(committed_user)
    async with worker() as db:
        (await db.get_one(User, committed_user.id)).credit_balance = 100
        await db.commit()

    # Bài 1: kho trống nên để khung chờ, không vẽ.
    first = await _write_slides(worker, committed_user)
    target = next(
        s
        for s in first.deck_json["slides"]
        if s["image_hint"] and s["layout"] not in LAYOUTS_WITHOUT_IMAGE
    )
    hint = target["image_hint"]
    assert (target["image_key"], drawn) == (None, [])

    # Giáo viên bấm tạo hình: vẽ một lần, trừ đúng 2 credit, vào kho.
    created = await api.post(
        f"{API}/lectures/{first.id}/images",
        headers=headers,
        json={"slides": [{"slide_id": target["slide_id"]}]},
    )
    assert created.status_code == 202, created.text
    assert await image_worker.run_image({}, created.json()["job"]["id"]) == "completed"
    element = await _element(worker, committed_user)
    assert (element.title, element.usage_count, len(drawn)) == (hint, 1, 1)
    assert await _spent(worker, committed_user) == [-10, -2]

    # Bài 2 cùng khái niệm: dùng lại, không vẽ, không thu thêm tiền hình.
    second = await _write_slides(worker, committed_user)
    same = _slides_named(second, hint)
    assert same and all(s["visual_element_id"] == str(element.id) for s in same)
    assert (await _element(worker, committed_user)).usage_count == 1 + len(same)
    assert len(drawn) == 1
    assert await _spent(worker, committed_user) == [-10, -2, -10]

    # Tự chọn hình từ kho cho một slide khác: miễn phí.
    other = next(
        s
        for s in second.deck_json["slides"]
        if s["layout"] not in LAYOUTS_WITHOUT_IMAGE and not s["visual_element_id"]
    )
    attached = await api.put(
        f"{API}/lectures/{second.id}/slides/{other['slide_id']}/image",
        headers=headers,
        files={"element_id": (None, str(element.id))},
    )
    assert attached.status_code == 200, attached.text
    assert await _spent(worker, committed_user) == [-10, -2, -10]

    # Admin ẩn hình: kho không còn hiện, bài 3 lại để khung chờ, bài cũ vẫn giữ hình.
    hidden = await api.patch(
        f"{API}/admin/elements/{element.id}",
        headers=auth_headers(admin),
        json={"status": "hidden"},
    )
    assert hidden.status_code == 200, hidden.text
    listed = await api.get(f"{API}/elements", headers=headers, params={"q": hint, "limit": 50})
    assert str(element.id) not in [item["id"] for item in listed.json()["items"]]
    third = await _write_slides(worker, committed_user)
    waiting = _slides_named(third, hint)
    assert waiting and all(s["image_key"] is None for s in waiting)
    assert len(drawn) == 1
    async with worker() as db:
        kept = await db.get_one(Lecture, second.id)
    assert all(s["image_key"] for s in _slides_named(kept, hint))
