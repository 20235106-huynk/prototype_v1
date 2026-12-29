"""Nghiệp vụ CRUD cho danh sách cách đọc riêng của từng tài khoản giáo viên."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.pronunciations import schemas
from app.domains.pronunciations.models import Pronunciation
from app.domains.pronunciations.schemas import (
    CreatePronunciationRequest,
    PronunciationResponse,
    UpdatePronunciationRequest,
)
from app.domains.pronunciations.text import PronunciationEntry, term_lookup_key


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Không tìm thấy mục cách đọc.",
    )


def _duplicate() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Từ này đã có trong danh sách cách đọc của bạn.",
    )


async def list_pronunciations(db: AsyncSession, user: User) -> list[PronunciationResponse]:
    rows = await db.scalars(
        select(Pronunciation)
        .where(Pronunciation.user_id == user.id)
        .order_by(Pronunciation.created_at.desc(), Pronunciation.id.desc())
    )
    return [PronunciationResponse.model_validate(row) for row in rows]


async def load_user_pronunciations(db: AsyncSession, user_id: UUID) -> list[PronunciationEntry]:
    rows = await db.execute(
        select(Pronunciation.term, Pronunciation.reading)
        .where(Pronunciation.user_id == user_id)
        .order_by(Pronunciation.created_at.desc(), Pronunciation.id.desc())
    )
    return [PronunciationEntry(term=term, reading=reading) for term, reading in rows]


async def create_pronunciation(
    db: AsyncSession, user: User, body: CreatePronunciationRequest
) -> PronunciationResponse:
    key = term_lookup_key(body.term)
    existing = await db.scalar(
        select(Pronunciation.id).where(
            Pronunciation.user_id == user.id,
            Pronunciation.term_key == key,
        )
    )
    if existing is not None:
        raise _duplicate()

    total = await db.scalar(
        select(func.count())
        .select_from(Pronunciation)
        .where(Pronunciation.user_id == user.id)
    )
    if (total or 0) >= schemas.MAX_PRONUNCIATIONS_PER_USER:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Mỗi tài khoản chỉ lưu tối đa {schemas.MAX_PRONUNCIATIONS_PER_USER} mục cách đọc.",
        )

    entry = Pronunciation(
        user_id=user.id,
        term=body.term,
        term_key=key,
        reading=body.reading,
    )
    db.add(entry)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise _duplicate() from exc
    await db.refresh(entry)
    return PronunciationResponse.model_validate(entry)


async def update_pronunciation(
    db: AsyncSession,
    user: User,
    pronunciation_id: UUID,
    body: UpdatePronunciationRequest,
) -> PronunciationResponse:
    entry = await db.scalar(
        select(Pronunciation).where(
            Pronunciation.id == pronunciation_id,
            Pronunciation.user_id == user.id,
        )
    )
    if entry is None:
        raise _not_found()

    if "term" in body.model_fields_set and body.term is not None:
        new_key = term_lookup_key(body.term)
        if new_key != entry.term_key:
            conflict = await db.scalar(
                select(Pronunciation.id).where(
                    Pronunciation.user_id == user.id,
                    Pronunciation.term_key == new_key,
                    Pronunciation.id != entry.id,
                )
            )
            if conflict is not None:
                raise _duplicate()
        entry.term = body.term
        entry.term_key = new_key

    if "reading" in body.model_fields_set:
        entry.reading = body.reading

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise _duplicate() from exc
    await db.refresh(entry)
    return PronunciationResponse.model_validate(entry)


async def delete_pronunciation(
    db: AsyncSession, user: User, pronunciation_id: UUID
) -> None:
    entry = await db.scalar(
        select(Pronunciation).where(
            Pronunciation.id == pronunciation_id,
            Pronunciation.user_id == user.id,
        )
    )
    if entry is None:
        raise _not_found()

    await db.delete(entry)
    await db.commit()
