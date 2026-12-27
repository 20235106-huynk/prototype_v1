from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.domains.auth.models import User, UserRole
from app.domains.credits.models import CreditTransactionType
from app.domains.credits.service import CreditService


class AuthService:
    @staticmethod
    async def authenticate(db: AsyncSession, email: str, password: str) -> User:
        result = await db.execute(select(User).where(User.email == email.lower().strip()))
        user = result.scalar_one_or_none()
        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is disabled.",
            )
        return user

    @staticmethod
    def issue_tokens(user: User) -> tuple[str, str]:
        access = create_access_token(
            subject=str(user.id),
            role=user.role.value,
            session_version=user.session_version,
        )
        refresh = create_refresh_token(
            subject=str(user.id),
            session_version=user.session_version,
        )
        return access, refresh

    @staticmethod
    async def refresh_tokens(db: AsyncSession, refresh_token: str) -> tuple[str, str]:
        try:
            payload = decode_token(refresh_token)
            if payload.get("type") != "refresh":
                raise ValueError("Expected a refresh token")
            user_id = UUID(payload["sub"])
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token.",
            ) from exc

        user = await db.get(User, user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is disabled.",
            )
        # Token cũ trước khi có trường ver được coi là phiên bản 0.
        if payload.get("ver", 0) != user.session_version:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been revoked.",
            )
        return AuthService.issue_tokens(user)

    @staticmethod
    async def create_user(
        db: AsyncSession,
        *,
        email: str,
        password: str,
        full_name: str = "",
        role: UserRole = UserRole.USER,
        initial_credits: int = 0,
        is_active: bool = True,
        created_by_id: UUID | None = None,
    ) -> User:
        normalized_email = email.lower().strip()
        existing = await db.execute(select(User).where(User.email == normalized_email))
        if existing.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Email '{normalized_email}' is already registered.",
            )

        user = User(
            email=normalized_email,
            full_name=full_name,
            hashed_password=hash_password(password),
            role=role,
            is_active=is_active,
            credit_balance=0,
        )
        db.add(user)
        await db.flush()

        if initial_credits > 0:
            await CreditService.adjust_credits(
                db,
                user_id=user.id,
                amount=initial_credits,
                tx_type=CreditTransactionType.ADMIN_GRANT,
                description="Initial account credit grant",
                created_by_id=created_by_id,
            )

        await db.commit()
        await db.refresh(user)
        return user
