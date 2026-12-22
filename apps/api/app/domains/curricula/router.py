"""5 endpoint /curricula (spec/06 mục 1.4). Nghiệp vụ nằm ở service.py."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Path, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.not_implemented import not_implemented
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
    not_implemented("PR-FLOW-12", "xem chương trình dạy")


# TODO(PR-CORE-03): Gắn rate_limit cho lệnh tạo có dùng AI (file hoặc chữ dán).
@curricula_router.post(
    "", response_model=CurriculumDetailResponse, status_code=status.HTTP_201_CREATED
)
async def create_curriculum(
    form: Annotated[CreateCurriculumForm, Form(media_type="multipart/form-data")],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurriculumDetailResponse:
    """Nạp chương trình dạy từ file (.xlsx/.docx/.pdf/.txt/.md), chữ dán hoặc bảng rỗng."""
    # TODO(PR-FLOW-12): Hỗ trợ đọc .xlsx bằng openpyxl; tách theo chặng cho bảng dài cả năm.
    # Có file hoặc chữ thì trả 202 vì AI tách bảng chạy nền. Áp hạn mức ngày
    # DAILY_FREE_CURRICULUM_EXTRACTIONS theo tài khoản (UTC); vượt ngưỡng thu COST_OVER_QUOTA_RUN.
    not_implemented("PR-FLOW-12", "nạp chương trình dạy")


@curricula_router.get("/{id}", response_model=CurriculumDetailResponse)
async def get_curriculum(
    curriculum_id: Annotated[UUID, Path(alias="id")],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurriculumDetailResponse:
    not_implemented("PR-FLOW-12", "xem chương trình dạy")


@curricula_router.put("/{id}", response_model=CurriculumDetailResponse)
async def update_curriculum(
    curriculum_id: Annotated[UUID, Path(alias="id")],
    body: UpdateCurriculumRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurriculumDetailResponse:
    not_implemented("PR-FLOW-12", "sửa chương trình dạy")


@curricula_router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_curriculum(
    curriculum_id: Annotated[UUID, Path(alias="id")],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    not_implemented("PR-FLOW-12", "xóa chương trình dạy")
