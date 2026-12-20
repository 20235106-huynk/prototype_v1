from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.credits.schemas import CreditBalanceResponse, CreditTransactionResponse

credits_router = APIRouter(prefix="/credits", tags=["Credits"])


@credits_router.get("", response_model=CreditBalanceResponse)
async def get_my_credits(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CreditBalanceResponse:
    result = await db.execute(
        select(CreditTransaction)
        .where(CreditTransaction.user_id == current_user.id)
        .order_by(CreditTransaction.created_at.desc())
        .limit(50)
    )
    txs = [CreditTransactionResponse.model_validate(t) for t in result.scalars().all()]
    return CreditBalanceResponse(credit_balance=current_user.credit_balance, transactions=txs)
