from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domains.credits.models import CreditTransactionType


class CreditAdjustRequest(BaseModel):
    amount: int
    description: str = Field(default="Admin quota adjustment", max_length=500)


class CreditTransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    lecture_job_id: UUID | None
    amount: int
    balance_after: int
    tx_type: CreditTransactionType
    description: str
    created_at: datetime


class CreditBalanceResponse(BaseModel):
    credit_balance: int
    transactions: list[CreditTransactionResponse]
