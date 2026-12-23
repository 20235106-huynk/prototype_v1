"""Test sổ cái credit: trừ đồng thời và hoàn tiền."""

import asyncio
import uuid
from collections.abc import AsyncGenerator

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction, CreditTransactionType
from app.domains.credits.service import CreditService
from app.domains.lectures.models import Lecture, LectureJob, RunKind

# TODO(PR-CORE-02): Gọi refund_for_job 2 lần cùng khóa (nối tiếp và song song) chỉ cộng 1 lần; khác
# khóa trên cùng job thì ghi cả hai.


def _user(credits: int) -> User:
    return User(
        email=f"{uuid.uuid4()}@example.com",
        hashed_password="not-a-real-hash",
        credit_balance=credits,
    )


@pytest.fixture
async def real_sessions() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    """Session có kết nối riêng và commit thật, để thử khóa dòng. Test phải tự xóa dữ liệu."""
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    await engine.dispose()


@pytest.fixture
async def committed_user(
    real_sessions: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[User, None]:
    user = _user(credits=30)
    async with real_sessions() as session:
        session.add(user)
        await session.commit()
    yield user
    async with real_sessions() as session:
        # Giao dịch credit bị xóa theo nhờ ON DELETE CASCADE.
        await session.execute(delete(User).where(User.id == user.id))
        await session.commit()


@pytest.mark.parametrize("user_already_loaded", [False, True])
async def test_concurrent_charges_cannot_overspend(
    real_sessions: async_sessionmaker[AsyncSession],
    committed_user: User,
    user_already_loaded: bool,
):
    both_connected = asyncio.Barrier(2)

    async def charge() -> tuple[int, int]:
        """Trả về (mã tiến trình PostgreSQL, số dư còn lại hoặc mã lỗi HTTP)."""
        async with real_sessions() as session:
            backend_pid = await session.scalar(select(func.pg_backend_pid()))
            # Giống request thật: get_current_user nạp user và giữ nó suốt request. Session chỉ
            # nhớ đối tượng còn được tham chiếu, nên phải gán vào biến.
            current_user = (
                await session.get(User, committed_user.id) if user_already_loaded else None
            )
            assert (current_user is not None) == user_already_loaded
            await both_connected.wait()
            try:
                tx = await CreditService.adjust_credits(
                    session,
                    user_id=committed_user.id,
                    amount=-25,
                    tx_type=CreditTransactionType.JOB_CHARGE,
                    description="Test charge",
                )
            except HTTPException as exc:
                return backend_pid, exc.status_code
            await session.commit()
            return backend_pid, tx.balance_after

    (pid_a, result_a), (pid_b, result_b) = await asyncio.gather(charge(), charge())

    assert pid_a != pid_b
    assert sorted([result_a, result_b]) == [5, 402]
    async with real_sessions() as session:
        balance = select(User.credit_balance).where(User.id == committed_user.id)
        assert await session.scalar(balance) == 5
        charges = select(CreditTransaction.amount).where(
            CreditTransaction.user_id == committed_user.id
        )
        assert (await session.scalars(charges)).all() == [-25]


async def test_refund_restores_balance_and_records_transaction(db_session: AsyncSession):
    user = _user(credits=5)
    lecture = Lecture(user=user, title="Quang hợp")
    job = LectureJob(user=user, lecture=lecture, kind=RunKind.SLIDES, credit_cost=10)
    db_session.add_all([user, lecture, job])
    await db_session.commit()

    await CreditService.refund_for_job(
        db_session, user_id=user.id, lecture_job_id=job.id, amount=10, reason="LLM timeout"
    )
    await db_session.commit()

    balance = await db_session.scalar(select(User.credit_balance).where(User.id == user.id))
    refund = (
        await db_session.scalars(
            select(CreditTransaction).where(CreditTransaction.user_id == user.id)
        )
    ).one()
    assert balance == 15
    assert refund.tx_type is CreditTransactionType.JOB_REFUND
    assert refund.amount == 10
    assert refund.balance_after == balance
    assert refund.lecture_job_id == job.id


async def test_zero_adjustment_is_rejected(db_session: AsyncSession):
    user = _user(credits=5)
    db_session.add(user)
    await db_session.commit()

    with pytest.raises(HTTPException) as error:
        await CreditService.adjust_credits(
            db_session,
            user_id=user.id,
            amount=0,
            tx_type=CreditTransactionType.ADMIN_GRANT,
            description="Nothing",
        )

    assert error.value.status_code == 400
