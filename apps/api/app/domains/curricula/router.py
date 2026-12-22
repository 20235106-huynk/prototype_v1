"""5 endpoint /curricula (spec/06 mục 1.4). Chưa đăng ký vào app."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.curricula.schemas import (
    CreateCurriculumForm,
    CurriculumDetailResponse,
    CurriculumResponse,
    UpdateCurriculumRequest,
)

curricula_router = APIRouter(prefix="/curricula", tags=["Curricula"])


@curricula_router.get("", response_model=list[CurriculumResponse])
async def list_curricula(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CurriculumResponse]:
    raise NotImplementedError("PR-FLOW-12")


# TODO(PR-CORE-03): Gắn rate_limit cho lệnh tạo có dùng AI (file hoặc chữ dán).
@curricula_router.post(
    "", response_model=CurriculumDetailResponse, status_code=status.HTTP_201_CREATED
)
async def create_curriculum(
    form: Annotated[CreateCurriculumForm, Form(media_type="multipart/form-data")],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurriculumDetailResponse:
    # TODO(PR-FLOW-12): Có file hoặc chữ thì trả 202 vì AI tách bảng chạy nền.
    raise NotImplementedError("PR-FLOW-12")


@curricula_router.get("/{curriculum_id}", response_model=CurriculumDetailResponse)
async def get_curriculum(
    curriculum_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurriculumDetailResponse:
    raise NotImplementedError("PR-FLOW-12")


@curricula_router.put("/{curriculum_id}", response_model=CurriculumDetailResponse)
async def update_curriculum(
    curriculum_id: UUID,
    body: UpdateCurriculumRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurriculumDetailResponse:
    raise NotImplementedError("PR-FLOW-12")


@curricula_router.delete("/{curriculum_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_curriculum(
    curriculum_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    raise NotImplementedError("PR-FLOW-12")
