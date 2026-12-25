"""Trang /admin không được đổi credit mà bỏ qua sổ cái."""

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.admin.views import AdminAuth, CreditTransactionAdmin, LectureJobAdmin, UserAdmin
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction

Sessions = async_sessionmaker[AsyncSession]


@pytest.fixture
def signed_in(monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions) -> None:
    async def allow(*_args: object) -> bool:
        return True

    monkeypatch.setattr(AdminAuth, "authenticate", allow)
    # Engine của app gắn với event loop khác, nên dùng session riêng của test.
    for view in (UserAdmin, CreditTransactionAdmin, LectureJobAdmin):
        monkeypatch.setattr(view, "session_maker", real_sessions)


@pytest.mark.usefixtures("signed_in")
async def test_user_form_cannot_change_balance(
    client: httpx.AsyncClient, real_sessions: Sessions, committed_user: User
):
    url = f"/admin/user/edit/{committed_user.id}"
    page = await client.get(url)
    assert page.status_code == 200
    assert 'name="full_name"' in page.text
    assert 'name="credit_balance"' not in page.text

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
