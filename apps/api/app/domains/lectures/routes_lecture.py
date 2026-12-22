"""Bài giảng: tạo, xem, sửa thông tin, xóa, nhân bản, theo dõi và dừng lần chạy."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.not_implemented import not_implemented
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.lectures.access import (
    get_owned_lecture,
    get_viewable_lecture,
    get_viewable_lecture_sse,
)
from app.domains.lectures.lecture_view import to_lecture_detail, to_lecture_summary
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import (
    CreateLectureRequest,
    LectureDetail,
    LectureEstimate,
    LectureRun,
    LectureSummary,
    UpdateLectureRequest,
)

router = APIRouter(prefix="/lectures", tags=["Lectures"])


@router.post("", response_model=LectureDetail, status_code=status.HTTP_201_CREATED)
async def create_lecture(
    body: CreateLectureRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Tạo bài nháp: không chạy AI, không trừ credit."""
    # TODO(PR-FLOW-03): Kiểm tra học liệu là của mình và gói môn dùng được, rồi lưu bài `draft`.
    # TODO(PR-FLOW-12): Có curriculum_item_id thì chép tên bài, lớp, objectives sang bài giảng.
    not_implemented("PR-FLOW-03", "tạo bài giảng")


@router.get("", response_model=list[LectureSummary])
async def list_lectures(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[LectureSummary]:
    result = await db.execute(
        select(Lecture)
        .options(selectinload(Lecture.jobs))
        .where(Lecture.user_id == current_user.id)
        .order_by(Lecture.created_at.desc())
        .limit(50)
    )
    return [to_lecture_summary(lecture) for lecture in result.scalars().all()]


@router.get("/{lecture_id}", response_model=LectureDetail)
async def get_lecture(
    lecture: Lecture = Depends(get_viewable_lecture),
    current_user: User = Depends(get_current_user),
) -> LectureDetail:
    owner = current_user if lecture.user_id == current_user.id else None
    return to_lecture_detail(lecture, owner=owner)


@router.patch("/{lecture_id}", response_model=LectureDetail)
async def update_lecture(
    body: UpdateLectureRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Sửa thông tin tiết dạy."""
    # TODO(PR-FLOW-03): content_version cũ thì 409; chỉ đổi trường được gửi.
    not_implemented("PR-FLOW-03", "sửa thông tin bài giảng")


@router.get("/{lecture_id}/estimate", response_model=LectureEstimate)
async def estimate_lecture(lecture: Lecture = Depends(get_viewable_lecture)) -> LectureEstimate:
    """Chi phí dự kiến. Web hỏi ở đây, không tự tính."""
    # TODO(PR-FLOW-02): Trả phí slide, hình, video lấy từ config.
    # TODO(PR-FLOW-07): video_update dùng chung hàm plan_video_update với lúc trừ tiền.
    not_implemented("PR-FLOW-02", "xem chi phí dự kiến")


@router.delete("/{lecture_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lecture(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Xóa bài và file của bài. Sổ cái credit giữ nguyên."""
    # TODO(PR-PIPE-09): Đang có lần chạy thì 409; xóa xong thì dọn file trên storage.
    not_implemented("PR-PIPE-09", "xóa bài giảng")


@router.post(
    "/{lecture_id}/duplicate", response_model=LectureDetail, status_code=status.HTTP_201_CREATED
)
async def duplicate_lecture(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Nhân bản thành bài mới, không tốn credit."""
    # TODO(PR-FLOW-09): Chép thông tin, dàn ý, slide và file hình; không chép video, lần chạy,
    # link chia sẻ. Đặt source_lecture_id.
    not_implemented("PR-FLOW-09", "nhân bản bài giảng")


@router.post("/{lecture_id}/runs/{job_id}/cancel", response_model=LectureRun)
async def cancel_lecture_run(
    job_id: UUID,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureRun:
    """Dừng một lần chạy đang hoạt động."""
    # TODO(PR-FLOW-11): Gọi cancel_run trong runs.py.
    not_implemented("PR-FLOW-11", "dừng lần chạy")


@router.get("/{lecture_id}/stream")
async def stream_lecture(lecture: Lecture = Depends(get_viewable_lecture_sse)) -> None:
    """Luồng SSE của lần chạy đang hoạt động."""
    # TODO(PR-FLOW-03): Đăng ký kênh Redis trước, rồi mới đọc DB gửi snapshot (LectureDetail).
    # Không giữ phiên DB trong lúc phát. Bài không có lần chạy thì đóng ngay sau snapshot.
    not_implemented("PR-FLOW-03", "xem tiến độ trực tiếp")
