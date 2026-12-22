"""Bước duyệt dàn ý: đề xuất, lưu, và soạn slide từ dàn ý."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.not_implemented import not_implemented
from app.domains.lectures.access import get_owned_lecture
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import LectureDetail, RunAccepted, SaveOutlineRequest

router = APIRouter(prefix="/lectures", tags=["Lectures: dàn ý"])


# TODO(PR-CORE-03): Các lệnh chạy AI dùng chung giới hạn 10 lần/phút theo user_id.
@router.post(
    "/{lecture_id}/outline", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def create_outline(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """AI đề xuất dàn ý (0 credit)."""
    # TODO(PR-FLOW-03): Quá MAX_OUTLINE_RUNS lần thành công thì từ chối; gọi start_run.
    not_implemented("PR-FLOW-03", "đề xuất dàn ý")


@router.put("/{lecture_id}/outline", response_model=LectureDetail)
async def save_outline(
    body: SaveOutlineRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Lưu dàn ý giáo viên đã sửa."""
    # TODO(PR-FLOW-03): content_version cũ thì 409; mã sec_XX không có thật thì 422.
    not_implemented("PR-FLOW-03", "lưu dàn ý")


@router.post(
    "/{lecture_id}/slides", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def create_slides(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """Duyệt dàn ý và soạn slide (COST_SLIDE_GENERATION)."""
    # TODO(PR-FLOW-04): Chưa có dàn ý thì 409; gọi start_run.
    not_implemented("PR-FLOW-04", "soạn slide")


@router.post(
    "/{lecture_id}/quick-create", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def quick_create(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """Tạo nhanh: đề xuất dàn ý rồi soạn slide luôn."""
    # TODO(PR-FLOW-04): Kiểm tra số dư ngay, chỉ trừ khi bắt đầu soạn slide. Thiếu credit lúc đó
    # thì dừng ở outline_ready.
    not_implemented("PR-FLOW-04", "tạo nhanh")
