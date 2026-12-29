"""Các endpoint /pronunciations cô lập theo từng tài khoản giáo viên."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.pronunciations import service
from app.domains.pronunciations.schemas import (
    CreatePronunciationRequest,
    PronunciationResponse,
    UpdatePronunciationRequest,
)

pronunciations_router = APIRouter(prefix="/pronunciations", tags=["Pronunciations"])


@pronunciations_router.get("", response_model=list[PronunciationResponse])
async def list_pronunciations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[PronunciationResponse]:
    return await service.list_pronunciations(db, current_user)


@pronunciations_router.post(
    "", response_model=PronunciationResponse, status_code=status.HTTP_201_CREATED
)
async def create_pronunciation(
    body: CreatePronunciationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PronunciationResponse:
    return await service.create_pronunciation(db, current_user, body)


@pronunciations_router.patch("/{pronunciation_id}", response_model=PronunciationResponse)
async def update_pronunciation(
    pronunciation_id: UUID,
    body: UpdatePronunciationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PronunciationResponse:
    return await service.update_pronunciation(db, current_user, pronunciation_id, body)


@pronunciations_router.delete("/{pronunciation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_pronunciation(
    pronunciation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await service.delete_pronunciation(db, current_user, pronunciation_id)
