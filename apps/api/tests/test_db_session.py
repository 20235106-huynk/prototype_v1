"""Fixture db_session không được để lại dữ liệu trong database."""

import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.domains.auth.models import User


def _user(email: str) -> User:
    return User(email=email, hashed_password="not-a-real-hash")


async def test_commit_is_invisible_outside_the_test(db_session: AsyncSession):
    email = f"{uuid.uuid4()}@example.com"
    db_session.add(_user(email))
    await db_session.commit()

    count = select(func.count()).select_from(User).where(User.email == email)
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    async with engine.connect() as other_connection:
        assert await other_connection.scalar(count) == 0
    assert await db_session.scalar(count) == 1


async def test_rollback_keeps_earlier_commits(db_session: AsyncSession):
    email = f"{uuid.uuid4()}@example.com"
    db_session.add(_user(email))
    await db_session.commit()

    db_session.add(_user(email))
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    count = select(func.count()).select_from(User).where(User.email == email)
    assert await db_session.scalar(count) == 1
