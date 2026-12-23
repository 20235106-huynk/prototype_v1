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


def _user(credits: int) -> User:
    return User(
        email=f"{uuid.uuid4()}@example.com",
        hashed_password="not-a-real-hash",
        credit_balance=credits,
    )


def _job(user_id: uuid.UUID) -> LectureJob:
    lecture = Lecture(user_id=user_id, title="Quang hợp")
    return LectureJob(user_id=user_id, lecture=lecture, kind=RunKind.SLIDES, credit_cost=10)


async def _user_with_job(session: AsyncSession, credits: int) -> tuple[User, LectureJob]:
    user = _user(credits)
    session.add(user)
    await session.flush()
    job = _job(user.id)
    session.add(job)
    await session.commit()
    return user, job


async def _balance(session: AsyncSession, user: User) -> int | None:
    return await session.scalar(select(User.credit_balance).where(User.id == user.id))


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
        assert await _balance(session, committed_user) == 5
        charges = select(CreditTransaction.amount).where(
            CreditTransaction.user_id == committed_user.id
        )
        assert (await session.scalars(charges)).all() == [-25]


async def test_refund_restores_balance_and_records_transaction(db_session: AsyncSession):
    user, job = await _user_with_job(db_session, credits=5)

    await CreditService.refund_for_job(
        db_session, user_id=user.id, lecture_job_id=job.id, amount=10, reason="LLM timeout"
    )
    await db_session.commit()

    balance = await _balance(db_session, user)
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


async def test_repeated_refund_returns_first_transaction(db_session: AsyncSession):
    user, job = await _user_with_job(db_session, credits=5)

    refunds = []
    for reason in ("Worker failed", "Stale job sweep"):
        refunds.append(
            await CreditService.refund_for_job(
                db_session, user_id=user.id, lecture_job_id=job.id, amount=10, reason=reason
            )
        )
        await db_session.commit()

    assert refunds[0].id == refunds[1].id
    assert await _balance(db_session, user) == 15


async def test_concurrent_refunds_pay_once(
    real_sessions: async_sessionmaker[AsyncSession], committed_user: User
):
    job = _job(committed_user.id)
    async with real_sessions() as session:
        session.add(job)
        await session.commit()
    both_connected = asyncio.Barrier(2)

    async def refund() -> uuid.UUID:
        async with real_sessions() as session:
            await session.connection()
            await both_connected.wait()
            tx = await CreditService.refund_for_job(
                session,
                user_id=committed_user.id,
                lecture_job_id=job.id,
                amount=10,
                reason="Worker failed",
            )
            await session.commit()
            return tx.id

    first, second = await asyncio.gather(refund(), refund())

    assert first == second
    async with real_sessions() as session:
        assert await _balance(session, committed_user) == 40


async def test_different_refund_keys_on_one_job_are_both_paid(db_session: AsyncSession):
    user, job = await _user_with_job(db_session, credits=0)

    for key, amount in ((f"image_failed_refund:{job.id}", 2), (None, 10)):
        await CreditService.refund_for_job(
            db_session,
            user_id=user.id,
            lecture_job_id=job.id,
            amount=amount,
            reason="Failed",
            idempotency_key=key,
        )
    await db_session.commit()

    keys = select(CreditTransaction.idempotency_key).where(CreditTransaction.user_id == user.id)
    assert set((await db_session.scalars(keys)).all()) == {
        f"image_failed_refund:{job.id}",
        f"job_fail_refund:{job.id}",
    }
    assert await _balance(db_session, user) == 12


async def test_adjustments_without_key_are_never_deduplicated(db_session: AsyncSession):
    user = _user(credits=0)
    db_session.add(user)
    await db_session.commit()

    for _ in range(2):
        await CreditService.adjust_credits(
            db_session,
            user_id=user.id,
            amount=50,
            tx_type=CreditTransactionType.ADMIN_GRANT,
            description="Monthly grant",
        )
    await db_session.commit()

    assert await _balance(db_session, user) == 100
