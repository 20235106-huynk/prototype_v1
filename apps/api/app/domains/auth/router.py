from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import rate_limit
from app.core.security import hash_password
from app.domains.auth.deps import get_current_user, require_admin
from app.domains.auth.models import User, UserRole
from app.domains.auth.schemas import (
    AdminCreateUserRequest,
    AdminUpdateUserRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.domains.auth.service import AuthService
from app.domains.credits.models import CreditTransactionType
from app.domains.credits.schemas import CreditAdjustRequest, CreditTransactionResponse
from app.domains.credits.service import CreditService

auth_router = APIRouter(prefix="/auth", tags=["Auth"])
admin_router = APIRouter(prefix="/admin", tags=["Admin"])


@auth_router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit("login", max_requests=10, window_seconds=60, by_ip=True))],
)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    user = await AuthService.authenticate(db, body.email, body.password)
    access, refresh = AuthService.issue_tokens(user)
    return TokenResponse(access_token=access, refresh_token=refresh)


@auth_router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)) -> User:
    if not settings.ALLOW_PUBLIC_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is disabled. Ask an administrator to create your account.",
        )
    return await AuthService.create_user(
        db,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        role=UserRole.USER,
        initial_credits=settings.DEFAULT_USER_CREDITS,
    )


@auth_router.post("/refresh", response_model=TokenResponse)
async def refresh_token(body: RefreshRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    access, refresh = await AuthService.refresh_tokens(db, body.refresh_token)
    return TokenResponse(access_token=access, refresh_token=refresh)


@auth_router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@auth_router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    current_user.revoke_sessions()
    await db.commit()
    # Biểu thức SQL làm thuộc tính hết hạn, đọc lại ngoài refresh sẽ lỗi MissingGreenlet.
    await db.refresh(current_user)


@admin_router.get("/users", response_model=list[UserResponse])
async def list_users(
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[User]:
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    return list(result.scalars().all())


@admin_router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    body: AdminCreateUserRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> User:
    return await AuthService.create_user(
        db,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        role=body.role,
        initial_credits=body.initial_credits,
        is_active=body.is_active,
        created_by_id=admin.id,
    )


@admin_router.patch("/users/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: UUID,
    body: AdminUpdateUserRequest,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> User:
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if body.full_name is not None:
        user.full_name = body.full_name
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.role is not None:
        user.role = body.role
    if body.new_password is not None:
        user.hashed_password = hash_password(body.new_password)
        user.revoke_sessions()

    await db.commit()
    await db.refresh(user)
    return user


@admin_router.post("/users/{user_id}/credits", response_model=CreditTransactionResponse)
async def adjust_user_credits(
    user_id: UUID,
    body: CreditAdjustRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> CreditTransactionResponse:
    tx_type = (
        CreditTransactionType.ADMIN_GRANT
        if body.amount > 0
        else CreditTransactionType.ADMIN_DEDUCT
    )
    tx = await CreditService.adjust_credits(
        db,
        user_id=user_id,
        amount=body.amount,
        tx_type=tx_type,
        description=body.description,
        created_by_id=admin.id,
    )
    await db.commit()
    await db.refresh(tx)
    return CreditTransactionResponse.model_validate(tx)
