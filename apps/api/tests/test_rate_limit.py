import uuid
from collections.abc import AsyncGenerator

import httpx
import pytest
import redis.asyncio as aioredis
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.core import rate_limit
from app.core.config import settings
from app.domains.auth.models import User
from app.main import app
from tests.conftest import auth_headers

API = settings.API_V1_PREFIX
LOGIN = f"{API}/auth/login"
WRONG_LOGIN = {"email": "nobody@example.com", "password": "wrong-password"}
# Giữ bản thật, vì conftest thay _hit bằng bộ đếm trong bộ nhớ.
real_hit = rate_limit._hit


async def test_login_is_limited_per_forwarded_ip(client: httpx.AsyncClient):
    # Bọc app như uvicorn chạy với --forwarded-allow-ips="*".
    proxied = httpx.ASGITransport(app=ProxyHeadersMiddleware(app, trusted_hosts="*"))
    async with httpx.AsyncClient(transport=proxied, base_url="http://test") as http:
        first = {"X-Forwarded-For": "203.0.113.1"}
        for _ in range(10):
            response = await http.post(LOGIN, json=WRONG_LOGIN, headers=first)
            assert response.status_code == 401

        blocked = await http.post(LOGIN, json=WRONG_LOGIN, headers=first)
        other = await http.post(LOGIN, json=WRONG_LOGIN, headers={"X-Forwarded-For": "203.0.113.2"})

    assert blocked.status_code == 429
    assert 0 < int(blocked.headers["Retry-After"]) <= 60
    assert "thử lại sau" in blocked.json()["detail"]
    assert other.status_code == 401


async def test_login_stays_limited_by_ip_with_a_token(client: httpx.AsyncClient, normal_user: User):
    for _ in range(10):
        await client.post(LOGIN, json=WRONG_LOGIN)

    response = await client.post(LOGIN, json=WRONG_LOGIN, headers=auth_headers(normal_user))

    assert response.status_code == 429


async def test_ai_runs_share_one_limit_per_user(
    client: httpx.AsyncClient, normal_user: User, admin_user: User
):
    lecture = f"{API}/lectures/{uuid.uuid4()}"
    teacher = auth_headers(normal_user)
    for path in ["outline", "slides", "quick-create", "images", "narration"] * 2:
        response = await client.post(f"{lecture}/{path}", headers=teacher, json={})
        assert response.status_code != 429

    for path in ["slides/s1/rewrite", "narration/preview", "videos"]:
        response = await client.post(f"{lecture}/{path}", headers=teacher, json={})
        assert response.status_code == 429
    pasted = await client.post(
        f"{API}/curricula", headers=teacher, data={"name": "Toán 6", "pasted_text": "Tuần 1"}
    )
    assert pasted.status_code == 429

    # Bảng rỗng không gọi AI; giáo viên khác cùng IP không bị khóa lây.
    empty = await client.post(f"{API}/curricula", headers=teacher, data={"name": "Toán 6"})
    assert empty.status_code == 201
    colleague = await client.post(f"{lecture}/outline", headers=auth_headers(admin_user))
    assert colleague.status_code == 404


async def test_pack_draft_is_limited_to_eight_per_minute(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    url = f"{API}/packs/generate-draft"
    for _ in range(8):
        response = await client.post(url, headers=user_headers, json={})
        assert response.status_code == 422

    response = await client.post(url, headers=user_headers, json={})

    assert response.status_code == 429


@pytest.fixture
async def redis_client(monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[aioredis.Redis, None]:
    # Client riêng vì mỗi test có event loop riêng.
    client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    monkeypatch.setattr(rate_limit, "get_redis", lambda: client)
    yield client
    await client.aclose()


async def test_redis_counter_expires_and_keeps_its_window(redis_client: aioredis.Redis):
    key = f"rate:test:{uuid.uuid4()}"

    assert await real_hit(key, 60) == (1, 60)
    await redis_client.expire(key, 30)
    count, seconds_left = await real_hit(key, 60)

    assert count == 2
    assert seconds_left <= 30
    await redis_client.delete(key)


async def test_counts_in_memory_when_redis_is_down(monkeypatch: pytest.MonkeyPatch):
    down = aioredis.from_url("redis://127.0.0.1:1/0")
    monkeypatch.setattr(rate_limit, "get_redis", lambda: down)

    assert (await real_hit("rate:test:down", 60))[0] == 1
    assert (await real_hit("rate:test:down", 60))[0] == 2
    await down.aclose()
