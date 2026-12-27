"""Trang /admin không được đổi credit mà bỏ qua sổ cái."""

import uuid
from collections.abc import AsyncGenerator

import httpx
import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.admin import views
from app.admin.views import (
    AdminAuth,
    CreditTransactionAdmin,
    CustomSubjectPackAdmin,
    LectureJobAdmin,
    UserAdmin,
)
from app.core.security import hash_password
from app.domains.auth.models import User, UserRole
from app.domains.credits.models import CreditTransaction
from app.domains.lectures.models import CustomSubjectPack
from app.main import app

Sessions = async_sessionmaker[AsyncSession]


@pytest.fixture
def signed_in(monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions) -> None:
    async def allow(*_args: object) -> bool:
        return True

    monkeypatch.setattr(AdminAuth, "authenticate", allow)
    # Engine của app gắn với event loop khác, nên dùng session riêng của test.
    for view in (UserAdmin, CreditTransactionAdmin, LectureJobAdmin):
        monkeypatch.setattr(view, "session_maker", real_sessions)


async def test_login_is_limited_per_ip(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions
):
    monkeypatch.setattr(views, "AsyncSessionLocal", real_sessions)
    wrong = {"username": "nobody@example.com", "password": "wrong-password"}

    # Mở trang đăng nhập không tính vào số lần thử.
    for _ in range(11):
        assert (await client.get("/admin/login")).status_code == 200
    for _ in range(10):
        assert (await client.post("/admin/login", data=wrong)).status_code == 400

    blocked = await client.post("/admin/login", data=wrong)
    assert blocked.status_code == 429
    assert "thử lại sau" in blocked.text

    other_ip = httpx.ASGITransport(app=app, client=("203.0.113.2", 1234))
    async with httpx.AsyncClient(transport=other_ip, base_url="http://test") as http:
        assert (await http.post("/admin/login", data=wrong)).status_code == 400


@pytest.mark.usefixtures("signed_in")
async def test_user_form_cannot_change_balance(
    client: httpx.AsyncClient, real_sessions: Sessions, committed_user: User
):
    url = f"/admin/user/edit/{committed_user.id}"
    page = await client.get(url)
    assert page.status_code == 200
    assert 'name="full_name"' in page.text
    assert 'name="credit_balance"' not in page.text
    assert 'name="custom_packs"' not in page.text

    response = await client.post(
        url,
        data={
            "email": committed_user.email,
            "full_name": "Tên mới",
            "hashed_password": "$argon2-not-a-real-hash",
            "role": "user",
            "is_active": "y",
            "daily_preview_count": "0",
            "credit_balance": "999",
            "save": "Save",
        },
    )

    assert response.status_code == 302
    async with real_sessions() as db:
        saved = await db.get_one(User, committed_user.id)
    assert (saved.full_name, saved.credit_balance) == ("Tên mới", 30)


@pytest.mark.usefixtures("signed_in")
async def test_ledger_is_read_only(
    client: httpx.AsyncClient, real_sessions: Sessions, committed_user: User
):
    assert (await client.get("/admin/credit-transaction/list")).status_code == 200
    assert (await client.get("/admin/credit-transaction/create")).status_code == 403
    response = await client.post(
        "/admin/credit-transaction/create", data={"user": str(committed_user.id), "amount": "5"}
    )
    assert response.status_code == 403
    async with real_sessions() as db:
        count = await db.scalar(
            select(func.count()).where(CreditTransaction.user_id == committed_user.id)
        )
    assert count == 0


@pytest.mark.usefixtures("signed_in")
async def test_run_form_cannot_change_refund(client: httpx.AsyncClient):
    page = await client.get("/admin/lecture-job/create")
    assert page.status_code == 200
    assert 'name="progress"' in page.text
    for name in ("credit_cost", "run_input", "deck_snapshot"):
        assert f'name="{name}"' not in page.text


@pytest.fixture
async def committed_admin(real_sessions: Sessions) -> AsyncGenerator[User, None]:
    admin = User(
        email=f"{uuid.uuid4()}@example.com",
        hashed_password=hash_password("test-only-password"),
        role=UserRole.ADMIN,
    )
    async with real_sessions() as db:
        db.add(admin)
        await db.commit()
    yield admin
    async with real_sessions() as db:
        # Gói môn bị xóa theo nhờ ON DELETE CASCADE.
        await db.execute(delete(User).where(User.id == admin.id))
        await db.commit()


async def test_pack_is_published_only_as_a_copy(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    real_sessions: Sessions,
    committed_user: User,
    committed_admin: User,
):
    monkeypatch.setattr(views, "AsyncSessionLocal", real_sessions)
    monkeypatch.setattr(CustomSubjectPackAdmin, "session_maker", real_sessions)
    pack = CustomSubjectPack(
        user_id=committed_user.id,
        slug=f"custom-{uuid.uuid4().hex[:8]}",
        name="Dược lý",
        pedagogical_framework="Ca lâm sàng",
        slide_blueprint_rules="Mở đầu, cơ chế, ca bệnh.",
        teacher_style_guidelines="Giảng ngắn gọn.",
        description="Cho năm ba",
        competency_standards=["Nắm cơ chế tác dụng"],
        preferred_layouts=["title", "two_column"],
        critic_rubric=["Bám sát tài liệu gốc"],
        standards_json={"note": "riêng của gói"},
        default_theme_name="minimal_slate",
        preferred_elements=["mini_quiz"],
        visual_style_prompt="flat icons",
        background_motif="clean_cards",
    )
    async with real_sessions() as db:
        db.add(pack)
        await db.commit()
    login = {"username": committed_admin.email, "password": "test-only-password"}
    assert (await client.post("/admin/login", data=login)).status_code == 302

    # Form không có đường nào bật công khai hay đổi chủ gói.
    form = await client.get(f"/admin/custom-subject-pack/edit/{pack.id}")
    assert form.status_code == 200
    for name in ("is_public", "user", "slug"):
        assert f'name="{name}"' not in form.text
    assert (await client.get("/admin/custom-subject-pack/create")).status_code == 403

    url = f"/admin/custom-subject-pack/action/publish-copy?pks={pack.id}"
    assert (await client.get(url)).status_code == 405
    assert (await client.post(url)).status_code == 303
    assert (await client.post(url)).status_code == 409

    async with real_sessions() as db:
        # Xóa Admin đã bấm nút thì bản sao vẫn còn.
        await db.execute(delete(User).where(User.id == committed_admin.id))
        copy_slug = pack.slug.replace("custom-", "public-")
        copy = await db.scalar(select(CustomSubjectPack).where(CustomSubjectPack.slug == copy_slug))
        original = await db.get_one(CustomSubjectPack, pack.id)
        await db.execute(delete(CustomSubjectPack).where(CustomSubjectPack.slug == copy_slug))
        await db.commit()
    assert (copy.is_public, copy.user_id) == (True, None)
    assert (original.is_public, original.user_id) == (False, committed_user.id)
    own = {"id", "user_id", "slug", "is_public", "created_at", "updated_at"}
    for column in set(CustomSubjectPack.__table__.columns.keys()) - own:
        assert getattr(copy, column) == getattr(original, column), column
