"""Đổi mật khẩu hoặc đăng xuất mọi thiết bị thì phiên cũ mất tác dụng (PR-CORE-07)."""

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.admin import views
from app.admin.views import UserAdmin
from app.core.config import settings
from app.core.security import hash_password
from app.domains.auth.models import User, UserRole
from app.domains.lectures.models import Lecture
from app.main import app
from tests.conftest import USER_PASSWORD

AUTH = "/api/v1/auth"
NEW_PASSWORD = "another-test-password"

Sessions = async_sessionmaker[AsyncSession]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def login(client: httpx.AsyncClient, user: User, password: str = USER_PASSWORD) -> dict:
    response = await client.post(f"{AUTH}/login", json={"email": user.email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


async def statuses(client: httpx.AsyncClient, tokens: dict) -> tuple[int, int]:
    """Mã trả về khi dùng access token và refresh token."""
    me = await client.get(f"{AUTH}/me", headers=bearer(tokens["access_token"]))
    refresh = await client.post(
        f"{AUTH}/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    return me.status_code, refresh.status_code


def legacy_token(user: User, kind: str) -> str:
    """Token cấp trước khi có số phiên bản phiên."""
    now = datetime.now(UTC)
    payload = {"sub": str(user.id), "type": kind, "iat": now, "exp": now + timedelta(hours=1)}
    if kind == "access":
        payload["role"] = user.role.value
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


async def change_password(
    client: httpx.AsyncClient, user: User, admin_headers: dict[str, str]
) -> None:
    response = await client.patch(
        f"/api/v1/admin/users/{user.id}",
        headers=admin_headers,
        json={"new_password": NEW_PASSWORD},
    )
    assert response.status_code == 200, response.text


async def test_password_change_revokes_old_tokens(
    client: httpx.AsyncClient,
    normal_user: User,
    admin_headers: dict[str, str],
):
    first, second = await login(client, normal_user), await login(client, normal_user)
    assert await statuses(client, first) == (200, 200)

    await change_password(client, normal_user, admin_headers)

    assert await statuses(client, first) == (401, 401)
    assert await statuses(client, second) == (401, 401)
    # Admin đổi hộ không bị ảnh hưởng, còn token cấp sau đó dùng bình thường.
    assert (await client.get(f"{AUTH}/me", headers=admin_headers)).status_code == 200
    fresh = await login(client, normal_user, NEW_PASSWORD)
    assert await statuses(client, fresh) == (200, 200)


async def test_refreshed_tokens_are_revoked_too(
    client: httpx.AsyncClient, normal_user: User, admin_headers: dict[str, str]
):
    await change_password(client, normal_user, admin_headers)
    tokens = await login(client, normal_user, NEW_PASSWORD)
    refreshed = await client.post(
        f"{AUTH}/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refreshed.status_code == 200
    # Cặp token làm mới phải mang số phiên bản hiện tại, và bị hủy ở lần đổi sau.
    assert await statuses(client, refreshed.json()) == (200, 200)

    await change_password(client, normal_user, admin_headers)
    assert await statuses(client, refreshed.json()) == (401, 401)


async def test_revoked_token_cannot_open_progress_stream(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    admin_headers: dict[str, str],
):
    lecture = Lecture(user_id=normal_user.id, title="Bài thử")
    db_session.add(lecture)
    await db_session.commit()
    token = (await login(client, normal_user))["access_token"]

    await change_password(client, normal_user, admin_headers)

    response = await client.get(f"/api/v1/lectures/{lecture.id}/stream", params={"token": token})
    assert response.status_code == 401


async def test_other_profile_changes_keep_sessions(
    client: httpx.AsyncClient, normal_user: User, admin_headers: dict[str, str]
):
    tokens = await login(client, normal_user)
    response = await client.patch(
        f"/api/v1/admin/users/{normal_user.id}", headers=admin_headers, json={"full_name": "Tên mới"}
    )
    assert response.status_code == 200
    assert await statuses(client, tokens) == (200, 200)


async def test_logout_all_revokes_every_device(
    client: httpx.AsyncClient, normal_user: User, admin_user: User
):
    here, elsewhere = await login(client, normal_user), await login(client, normal_user)
    other_account = await login(client, admin_user)
    assert (await client.post(f"{AUTH}/logout-all")).status_code == 401

    response = await client.post(f"{AUTH}/logout-all", headers=bearer(here["access_token"]))

    assert (response.status_code, response.content) == (204, b"")
    assert await statuses(client, here) == (401, 401)
    assert await statuses(client, elsewhere) == (401, 401)
    assert await statuses(client, other_account) == (200, 200)
    # Mật khẩu không đổi nên vẫn đăng nhập lại được.
    assert await statuses(client, await login(client, normal_user)) == (200, 200)


async def test_tokens_from_before_this_change_work_until_revoked(
    client: httpx.AsyncClient, normal_user: User, admin_headers: dict[str, str]
):
    legacy = {
        "access_token": legacy_token(normal_user, "access"),
        "refresh_token": legacy_token(normal_user, "refresh"),
    }
    assert await statuses(client, legacy) == (200, 200)

    await change_password(client, normal_user, admin_headers)

    assert await statuses(client, legacy) == (401, 401)


@pytest.fixture
async def panel_admin(
    monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions
) -> AsyncGenerator[User, None]:
    """Admin có thật trong DB: trang /admin mở kết nối riêng, không đi qua db_session."""
    monkeypatch.setattr(views, "AsyncSessionLocal", real_sessions)
    monkeypatch.setattr(UserAdmin, "session_maker", real_sessions)
    admin = User(
        email=f"{uuid.uuid4()}@example.com",
        full_name="Quản trị",
        hashed_password=hash_password(USER_PASSWORD),
        role=UserRole.ADMIN,
    )
    async with real_sessions() as db:
        db.add(admin)
        await db.commit()
    yield admin
    async with real_sessions() as db:
        await db.execute(delete(User).where(User.id == admin.id))
        await db.commit()


async def panel_login(http: httpx.AsyncClient, admin: User) -> None:
    form = {"username": admin.email, "password": USER_PASSWORD}
    assert (await http.post("/admin/login", data=form)).status_code == 302
    assert (await http.get("/admin/user/list")).status_code == 200


async def save_user_form(http: httpx.AsyncClient, user: User, **changes: str) -> None:
    form = {
        "email": user.email,
        "full_name": user.full_name,
        "hashed_password": user.hashed_password,
        "role": user.role.value,
        "is_active": "y",
        "daily_preview_count": "0",
        "save": "Save",
    }
    response = await http.post(f"/admin/user/edit/{user.id}", data=form | changes)
    assert response.status_code == 302, response.text


async def session_version(sessions: Sessions, user: User) -> int:
    async with sessions() as db:
        return (await db.get_one(User, user.id)).session_version


async def test_panel_password_change_signs_out_that_admin(
    client: httpx.AsyncClient, real_sessions: Sessions, panel_admin: User
):
    await panel_login(client, panel_admin)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as other_browser:
        await panel_login(other_browser, panel_admin)

        # Form luôn gửi lại chuỗi băm cũ: chỉ sửa tên thì không ai bị thoát.
        await save_user_form(client, panel_admin, full_name="Tên mới")
        assert await session_version(real_sessions, panel_admin) == 0
        assert (await other_browser.get("/admin/user/list")).status_code == 200

        await save_user_form(client, panel_admin, hashed_password=NEW_PASSWORD)
        assert await session_version(real_sessions, panel_admin) == 1
        for browser in (client, other_browser):
            page = await browser.get("/admin/user/list")
            assert page.status_code == 302
            assert "/admin/login" in page.headers["location"]


async def test_panel_form_hides_session_version(client: httpx.AsyncClient, panel_admin: User):
    await panel_login(client, panel_admin)
    page = await client.get(f"/admin/user/edit/{panel_admin.id}")
    assert page.status_code == 200
    assert 'name="full_name"' in page.text
    assert 'name="session_version"' not in page.text
