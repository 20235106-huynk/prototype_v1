"""Test đăng nhập, làm mới token và phân quyền admin."""

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token
from app.domains.auth.models import User
from app.domains.lectures.models import Lecture
from tests.conftest import USER_PASSWORD

AUTH = "/api/v1/auth"


async def test_login_returns_working_token(client: httpx.AsyncClient, normal_user: User):
    # Email gõ hoa vẫn phải vào được.
    body = {"email": normal_user.email.upper(), "password": USER_PASSWORD}
    response = await client.post(f"{AUTH}/login", json=body)

    assert response.status_code == 200
    token = response.json()["access_token"]
    me = await client.get(f"{AUTH}/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["id"] == str(normal_user.id)


async def test_wrong_password_and_unknown_email_look_the_same(
    client: httpx.AsyncClient, normal_user: User
):
    wrong_password = await client.post(
        f"{AUTH}/login", json={"email": normal_user.email, "password": "wrong-password"}
    )
    unknown_email = await client.post(
        f"{AUTH}/login", json={"email": "nobody@example.com", "password": "wrong-password"}
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


async def test_register_is_closed_by_default(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "ALLOW_PUBLIC_REGISTRATION", False)
    response = await client.post(
        f"{AUTH}/register", json={"email": "new@example.com", "password": USER_PASSWORD}
    )
    assert response.status_code == 403


async def test_refresh_token_issues_new_access_token(client: httpx.AsyncClient, normal_user: User):
    refresh = create_refresh_token(subject=str(normal_user.id))
    response = await client.post(f"{AUTH}/refresh", json={"refresh_token": refresh})

    assert response.status_code == 200
    token = response.json()["access_token"]
    me = await client.get(f"{AUTH}/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200


async def test_tokens_cannot_be_swapped(client: httpx.AsyncClient, normal_user: User):
    access = create_access_token(subject=str(normal_user.id), role="user")
    refresh = create_refresh_token(subject=str(normal_user.id))

    as_refresh = await client.post(f"{AUTH}/refresh", json={"refresh_token": access})
    as_access = await client.get(f"{AUTH}/me", headers={"Authorization": f"Bearer {refresh}"})

    assert as_refresh.status_code == 401
    assert as_access.status_code == 401


async def test_admin_routes_need_admin_role(
    client: httpx.AsyncClient,
    normal_user: User,
    user_headers: dict[str, str],
    admin_headers: dict[str, str],
):
    url = "/api/v1/admin/users"
    assert (await client.get(url)).status_code == 401
    assert (await client.get(url, headers=user_headers)).status_code == 403
    assert (await client.get(url, headers=admin_headers)).status_code == 200

    # User thường không tự cộng credit cho mình được.
    grant = await client.post(
        f"{url}/{normal_user.id}/credits",
        headers=user_headers,
        json={"amount": 1000, "description": "self grant"},
    )
    assert grant.status_code == 403


async def test_role_comes_from_database_not_from_token(
    client: httpx.AsyncClient, normal_user: User
):
    token = create_access_token(subject=str(normal_user.id), role="admin")
    response = await client.get(
        "/api/v1/admin/users", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 403


async def test_disabled_user_is_blocked_everywhere(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    admin_headers: dict[str, str],
):
    lecture = Lecture(user_id=normal_user.id, title="Bài thử")
    db_session.add(lecture)
    await db_session.commit()

    disabled = await client.patch(
        f"/api/v1/admin/users/{normal_user.id}", headers=admin_headers, json={"is_active": False}
    )
    assert disabled.status_code == 200

    # Token cũ còn hạn nhưng phải mất tác dụng ngay.
    token = user_headers["Authorization"].removeprefix("Bearer ")
    refresh = create_refresh_token(subject=str(normal_user.id))
    login = {"email": normal_user.email, "password": USER_PASSWORD}
    responses = [
        await client.get(f"{AUTH}/me", headers=user_headers),
        await client.get(f"/api/v1/lectures/{lecture.id}/stream", params={"token": token}),
        await client.post(f"{AUTH}/refresh", json={"refresh_token": refresh}),
        await client.post(f"{AUTH}/login", json=login),
    ]
    assert [response.status_code for response in responses] == [403, 403, 403, 403]
