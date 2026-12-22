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
    """AI đề xuất dàn ý (0 credit trong hạn mức ngày, vượt ngưỡng thu COST_OVER_QUOTA_RUN)."""
    # TODO(PR-FLOW-03): Kiểm tra hạn mức ngày DAILY_FREE_OUTLINE_RUNS theo tài khoản (UTC, chỉ
    # đếm lần thành công); vượt ngưỡng thì thu COST_OVER_QUOTA_RUN rồi gọi start_run.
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
    """Tạo nhanh: thu luôn COST_SLIDE_GENERATION ngay từ đầu trên một lần chạy slides."""
    # TODO(PR-FLOW-04): Gọi start_run(kind="slides", run_input={"propose_outline": True}),
    # thu COST_SLIDE_GENERATION ngay từ đầu; tự lên dàn ý rồi soạn slide liền mạch, lỗi chặng nào
    # cũng hoàn đủ 10 credit.
    not_implemented("PR-FLOW-04", "tạo nhanh")
