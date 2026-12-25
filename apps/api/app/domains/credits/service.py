from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction, CreditTransactionType


class CreditService:
    @staticmethod
    async def adjust_credits(
        db: AsyncSession,
        *,
        user_id: UUID,
        amount: int,
        tx_type: CreditTransactionType,
        description: str,
        lecture_job_id: UUID | None = None,
        created_by_id: UUID | None = None,
        idempotency_key: str | None = None,
    ) -> CreditTransaction:
        """Add or deduct credits. A repeated idempotency_key returns the first transaction."""
        if amount == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Credit adjustment amount must be non-zero.",
            )

        # Lock the user row inside the current DB transaction so concurrent requests
        # cannot double-spend the remaining balance. populate_existing re-reads the balance:
        # get_current_user already loaded this user, and that copy may be stale by now.
        result = await db.execute(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        # Checked only after taking the lock, so a concurrent call with the same key has
        # already committed. A key used by another user still fails on the unique index.
        if idempotency_key is not None:
            existing = await db.scalar(
                select(CreditTransaction).where(
                    CreditTransaction.idempotency_key == idempotency_key,
                    CreditTransaction.user_id == user_id,
                )
            )
            if existing is not None:
                return existing

        new_balance = user.credit_balance + amount
        if new_balance < 0:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=(
                    f"Insufficient credits. Required {abs(amount)}, "
                    f"available {user.credit_balance}."
                ),
            )

        user.credit_balance = new_balance
        tx = CreditTransaction(
            user_id=user.id,
            lecture_job_id=lecture_job_id,
            amount=amount,
            balance_after=new_balance,
            tx_type=tx_type,
            description=description,
            created_by_id=created_by_id,
            idempotency_key=idempotency_key,
        )
        db.add(tx)
        await db.flush()
        return tx

    @staticmethod
    async def charge_for_job(
        db: AsyncSession,
        *,
        user_id: UUID,
        lecture_job_id: UUID,
        cost: int,
        description: str,
    ) -> CreditTransaction:
        """Charge for a lecture run. Only start_run (lectures/runs.py) should call this."""
        return await CreditService.adjust_credits(
            db,
            user_id=user_id,
            amount=-abs(cost),
            tx_type=CreditTransactionType.JOB_CHARGE,
            description=description,
            lecture_job_id=lecture_job_id,
        )

    @staticmethod
    async def refund_for_job(
        db: AsyncSession,
        *,
        user_id: UUID,
        lecture_job_id: UUID,
        amount: int,
        reason: str,
        idempotency_key: str | None = None,
        job_deleted: bool = False,
    ) -> CreditTransaction:
        """Refund a run once. Partial refunds on the same run need their own key.

        With job_deleted the ledger row does not link to the run, but the key stays the same, so
        a run refunded before it was deleted is not refunded again.
        """
        return await CreditService.adjust_credits(
            db,
            user_id=user_id,
            amount=abs(amount),
            tx_type=CreditTransactionType.JOB_REFUND,
            description=f"Refund: {reason}",
            lecture_job_id=None if job_deleted else lecture_job_id,
            idempotency_key=idempotency_key or f"job_fail_refund:{lecture_job_id}",
        )
