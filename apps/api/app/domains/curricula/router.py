"""Các endpoint /curricula (spec/06 mục 1.4). Nghiệp vụ nằm ở service.py."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Path, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import limit_ai_run
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.cleanup import FileOwner, remove_files_twice
from app.domains.curricula import service
from app.domains.curricula.models import CurriculumStatus
from app.domains.curricula.schemas import (
    CreateCurriculumForm,
    CurriculumDetailResponse,
    CurriculumResponse,
    ExtractionQuota,
    UpdateCurriculumRequest,
)

curricula_router = APIRouter(prefix="/curricula", tags=["Curricula"])


@curricula_router.get("", response_model=list[CurriculumResponse])
async def list_curricula(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CurriculumResponse]:
    return await service.list_curricula(db, current_user)


@curricula_router.post(
    "", response_model=CurriculumDetailResponse, status_code=status.HTTP_201_CREATED
)
async def create_curriculum(
    form: Annotated[CreateCurriculumForm, Form(media_type="multipart/form-data")],
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurriculumDetailResponse:
    """Nạp chương trình dạy từ file (.xlsx/.docx/.pdf/.txt/.md), chữ dán hoặc bảng rỗng."""
    # Bảng rỗng không gọi AI nên không tính vào hạn mức.
    if form.file or form.pasted_text:
        await limit_ai_run(request)
    created = await service.create_curriculum(db, current_user, form)
    if created.status == CurriculumStatus.EXTRACTING:
        response.status_code = status.HTTP_202_ACCEPTED
    return created


# Phải khai báo trước "/{id}", nếu không "quota" bị coi là mã chương trình.
@curricula_router.get("/quota", response_model=ExtractionQuota)
async def get_extraction_quota(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ExtractionQuota:
    return await service.extraction_quota(db, current_user)


@curricula_router.get("/{id}", response_model=CurriculumDetailResponse)
async def get_curriculum(
    curriculum_id: Annotated[UUID, Path(alias="id")],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurriculumDetailResponse:
    return await service.get_curriculum(db, current_user, curriculum_id)


@curricula_router.put("/{id}", response_model=CurriculumDetailResponse)
async def update_curriculum(
    curriculum_id: Annotated[UUID, Path(alias="id")],
    body: UpdateCurriculumRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurriculumDetailResponse:
    return await service.update_curriculum(db, current_user, curriculum_id, body)


@curricula_router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_curriculum(
    curriculum_id: Annotated[UUID, Path(alias="id")],
    background: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    owner_id = await service.delete_curriculum(db, current_user, curriculum_id)
    background.add_task(remove_files_twice, FileOwner.CURRICULUM, curriculum_id, owner_id)
