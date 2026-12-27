"""Ngoài máy dev và test, ứng dụng không được chạy với khóa mặc định hoặc quá ngắn."""

import httpx
import pytest
from fastapi import FastAPI, Request
from pydantic import ValidationError
from sqladmin import Admin

from app.admin.views import AdminAuth, create_admin_auth
from app.core.config import Settings, settings
from app.core.database import engine

GOOD = {
    "SECRET_KEY": "s" * 32,
    "ADMIN_SESSION_SECRET_KEY": "a" * 32,
    "REMOTION_API_TOKEN": "r" * 32,
    "FIRST_ADMIN_PASSWORD": "p" * 15,
}


@pytest.fixture(autouse=True)
def no_secrets_in_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in GOOD:
        monkeypatch.delenv(name, raising=False)


def _settings(env: str, **values: str) -> Settings:
    return Settings(_env_file=None, APP_ENV=env, **values)


@pytest.mark.parametrize("env", ["development", "test"])
def test_defaults_work_on_dev_machines(env: str):
    assert _settings(env).is_local


@pytest.mark.parametrize("env", ["production", "staging", "Development", ""])
def test_defaults_are_refused_elsewhere(env: str):
    with pytest.raises(ValidationError) as error:
        _settings(env)

    assert all(name in str(error.value) for name in GOOD)


def test_real_secrets_are_accepted():
    assert not _settings("production", **GOOD).is_local


@pytest.mark.parametrize("name", GOOD)
def test_short_secret_is_refused_without_printing_it(name: str):
    values = GOOD | {name: GOOD[name][:-1]}

    with pytest.raises(ValidationError) as error:
        _settings("production", **values)

    message = str(error.value) + repr(error.value)
    assert name in message
    assert not any(value in message for value in values.values())


def test_admin_key_must_differ_from_jwt_key():
    with pytest.raises(ValidationError, match="phải khác SECRET_KEY"):
        _settings("production", **GOOD | {"ADMIN_SESSION_SECRET_KEY": GOOD["SECRET_KEY"]})


@pytest.mark.parametrize(("env", "secure"), [("production", True), ("development", False)])
async def test_admin_cookie_is_https_only_outside_dev(
    monkeypatch: pytest.MonkeyPatch, env: str, secure: bool
):
    async def login(_self: AdminAuth, request: Request) -> bool:
        request.session["admin_user_id"] = "1"
        return True

    monkeypatch.setattr(AdminAuth, "login", login)
    monkeypatch.setattr(settings, "APP_ENV", env)
    app = FastAPI()
    Admin(app, engine, authentication_backend=create_admin_auth())

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://test"
    ) as http:
        response = await http.post("/admin/login", data={"username": "a", "password": "b"})

    assert response.status_code == 302
    assert ("; secure" in response.headers["set-cookie"]) is secure


def test_admin_cookie_uses_its_own_key():
    [session] = create_admin_auth().middlewares

    assert session.kwargs["secret_key"] == settings.ADMIN_SESSION_SECRET_KEY
    assert settings.ADMIN_SESSION_SECRET_KEY != settings.SECRET_KEY
