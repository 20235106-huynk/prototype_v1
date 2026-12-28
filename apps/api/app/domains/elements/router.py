"""API kho hình tái sử dụng: tìm kiếm cho giáo viên và duyệt cho Admin."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.storage import get_private_storage
from app.domains.auth.deps import get_current_user, require_admin
from app.domains.auth.models import User
from app.domains.elements.models import ElementKind
from app.domains.elements.schemas import ElementPage, ElementResponse, UpdateElementRequest
from app.domains.elements.service import search_elements, update_element

elements_router = APIRouter(prefix="/elements", tags=["Elements"])
admin_elements_router = APIRouter(prefix="/admin/elements", tags=["Admin"])


@elements_router.get("", response_model=ElementPage)
async def list_elements(
    subject_pack: str | None = Query(default=None, max_length=64),
    kind: ElementKind | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=24, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ElementPage:
    """Tìm và lọc hình công khai trong kho."""
    rows, total = await search_elements(
        db,
        subject_pack=subject_pack,
        kind=kind,
        q=q,
        limit=limit,
        offset=offset,
    )
    urls = await get_private_storage().get_signed_urls(row.storage_key for row in rows)
    items = [ElementResponse.from_element(row, urls[row.storage_key]) for row in rows]
    return ElementPage(items=items, total=total)


@admin_elements_router.patch("/{element_id}", response_model=ElementResponse)
async def review_element(
    element_id: UUID,
    body: UpdateElementRequest,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> ElementResponse:
    """Admin duyệt trạng thái, đổi tên hiển thị hoặc thẻ của hình trong kho."""
    element = await update_element(db, element_id, body)
    urls = await get_private_storage().get_signed_urls([element.storage_key])
    return ElementResponse.from_element(element, urls[element.storage_key])
