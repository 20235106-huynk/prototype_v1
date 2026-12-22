import math
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction, CreditTransactionType
from app.domains.lectures.models import LectureOutputMode


class CreditService:
    @staticmethod
    # TODO(PR-FLOW-02): Thay phí gộp bằng phí theo từng lần chạy; video dùng COST_VIDEO_EXPORT.
    def estimate_job_cost(
        output_mode: LectureOutputMode,
        include_images: bool,
        target_slide_count: int = 6,
    ) -> int:
        cost = (
            settings.COST_VIDEO_GENERATION
            if output_mode == LectureOutputMode.VIDEO
            else settings.COST_SLIDE_GENERATION
        )
        if include_images:
            # Roughly half of the deck carries AI illustrations (3 images for a 6-slide deck)
            illustrated = max(1, min(10, math.ceil(target_slide_count * 0.5)))
            cost += settings.COST_IMAGE_PER_SLIDE * illustrated
        return cost

    @staticmethod
    # TODO(PR-FLOW-02): Bỏ hàm này.
    # TODO(PR-FLOW-07): Thêm plan_video_update: slide phải viết lại lời, phải đọc lại giọng và phí
    # (2 + 1 mỗi slide, tối đa 15). /estimate dùng chung hàm này.
    def estimate_upgrade_delta(
        previous_mode: LectureOutputMode,
        next_mode: LectureOutputMode,
    ) -> int:
        if (
            previous_mode == LectureOutputMode.SLIDES
            and next_mode == LectureOutputMode.VIDEO
        ):
            return max(0, settings.COST_VIDEO_GENERATION - settings.COST_SLIDE_GENERATION)
        return 0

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
        # cannot double-spend the remaining balance.
        result = await db.execute(select(User).where(User.id == user_id).with_for_update())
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
