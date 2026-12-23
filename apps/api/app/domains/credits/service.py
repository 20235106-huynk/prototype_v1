from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction, CreditTransactionType


class CreditService:
    # TODO(PR-FLOW-07): Thêm plan_video_update: slide phải viết lại lời, phải đọc lại giọng và phí
    # (COST_VIDEO_UPDATE_BASE + COST_VIDEO_UPDATE_PER_SLIDE mỗi slide, tối đa COST_VIDEO_EXPORT).
    # /estimate dùng chung hàm này.
    @staticmethod
    # TODO(PR-CORE-02): Nhận thêm idempotency_key; sau khi khóa dòng user mà khóa đã có thì trả giao
    # dịch cũ.
    async def adjust_credits(
        db: AsyncSession,
        *,
        user_id: UUID,
        amount: int,
        tx_type: CreditTransactionType,
        description: str,
        lecture_job_id: UUID | None = None,
        created_by_id: UUID | None = None,
    ) -> CreditTransaction:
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
        )
        db.add(tx)
        await db.flush()
        return tx

    @staticmethod
    # TODO(PR-FLOW-02): Chỉ start_run (runs.py) được trừ credit cho bài giảng.
    async def charge_for_job(
        db: AsyncSession,
        *,
        user_id: UUID,
        lecture_job_id: UUID,
        cost: int,
        description: str,
    ) -> CreditTransaction:
        return await CreditService.adjust_credits(
            db,
            user_id=user_id,
            amount=-abs(cost),
            tx_type=CreditTransactionType.JOB_CHARGE,
            description=description,
            lecture_job_id=lecture_job_id,
        )

    @staticmethod
    # TODO(PR-CORE-02): Nhận idempotency_key, mặc định job_fail_refund:{lecture_job_id}.
    async def refund_for_job(
        db: AsyncSession,
        *,
        user_id: UUID,
        lecture_job_id: UUID,
        amount: int,
        reason: str,
    ) -> CreditTransaction:
        return await CreditService.adjust_credits(
            db,
            user_id=user_id,
            amount=abs(amount),
            tx_type=CreditTransactionType.JOB_REFUND,
            description=f"Refund: {reason}",
            lecture_job_id=lecture_job_id,
        )
