"""Bước gửi học sinh: lời đọc, nghe thử, dựng video và tải video."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.not_implemented import not_implemented
from app.domains.lectures.access import get_owned_lecture, get_viewable_lecture
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import (
    CreateVideoRequest,
    NarrationPreviewRequest,
    NarrationPreviewResponse,
    NarrationRequest,
    RunAccepted,
)

router = APIRouter(prefix="/lectures", tags=["Lectures: video"])


@router.post(
    "/{lecture_id}/narration", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def create_narration(
    body: NarrationRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """AI viết lời đọc cho slide còn thiếu hoặc đã cũ (0 credit trong hạn mức ngày)."""
    # TODO(PR-FLOW-06): Kiểm tra hạn mức ngày DAILY_FREE_NARRATION_RUNS theo tài khoản (UTC, chỉ
    # đếm lần thành công); vượt ngưỡng thu COST_OVER_QUOTA_RUN; gọi start_run với kind = narration.
    not_implemented("PR-FLOW-06", "viết lời đọc")


@router.post("/{lecture_id}/narration/preview", response_model=NarrationPreviewResponse)
async def preview_narration(
    body: NarrationPreviewRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> NarrationPreviewResponse:
    """Nghe thử lời đọc của một slide (0 credit trong hạn mức ngày)."""
    # TODO(PR-FLOW-06): Đoạn đã có (cùng audio_hash) thì trả lại, không tính lượt. Hạn mức miễn
    # phí ngày là DAILY_FREE_NARRATION_PREVIEWS trên tài khoản (UTC); vượt ngưỡng thu
    # COST_OVER_QUOTA_RUN (lỗi thì hoàn).
    not_implemented("PR-FLOW-06", "nghe thử lời đọc")


@router.post(
    "/{lecture_id}/videos", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def create_video(
    body: CreateVideoRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """Dựng video từ bản chụp slide hiện tại."""
    # TODO(PR-FLOW-07): Lời đọc thiếu hoặc cũ thì 409 kèm slide_id; chụp slide vào deck_snapshot;
    # gọi start_run với phí lần đầu hoặc phí cập nhật.
    not_implemented("PR-FLOW-07", "dựng video")


@router.get("/{lecture_id}/video.mp4", response_class=Response)
async def download_video(lecture: Lecture = Depends(get_viewable_lecture)) -> Response:
    """Tải video mới nhất qua URL có hạn."""
    # TODO(PR-FLOW-08): Chuyển hướng sang URL có hạn; chưa có video thì 404.
    not_implemented("PR-FLOW-08", "tải video")
