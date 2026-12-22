"""Bước sửa slide: lưu, khôi phục, soạn lại, thêm hình, tải PowerPoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.not_implemented import not_implemented
from app.domains.lectures.access import get_owned_lecture, get_viewable_lecture
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import (
    AttachImageForm,
    CreateImagesRequest,
    LectureDetail,
    RunAccepted,
    SaveDeckRequest,
)

router = APIRouter(prefix="/lectures", tags=["Lectures: slide"])


@router.patch("/{lecture_id}/deck", response_model=LectureDetail)
async def save_deck(
    body: SaveDeckRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Lưu slide đã sửa (0 credit). Không chạy xuất file."""
    # TODO(PR-FLOW-05): AI đang ghi nội dung hoặc content_version cũ thì 409; lưu xong tăng số này.
    # Máy chủ giữ media theo slide_id. Slide đổi nội dung thì teacher_edited = true, không đổi
    # grounding_status; chỉ nút "Tôi đã kiểm tra" đặt teacher_reviewed.
    not_implemented("PR-FLOW-05", "lưu slide")


@router.post("/{lecture_id}/deck/restore", response_model=LectureDetail)
async def restore_deck(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Đổi chỗ slide hiện tại với bản trước lần AI ghi đè."""
    # TODO(PR-FLOW-05): Đổi chỗ deck_json và deck_previous_json.
    not_implemented("PR-FLOW-05", "khôi phục bản slide trước")


@router.post(
    "/{lecture_id}/slides/{slide_id}/rewrite",
    response_model=RunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def rewrite_slide(
    slide_id: str,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """AI soạn lại một slide (COST_SLIDE_REWRITE)."""
    # TODO(PR-FLOW-05): Gọi start_run với kind = slide_rewrite, target_slide_ids = [slide_id].
    not_implemented("PR-FLOW-05", "AI soạn lại slide")


@router.post(
    "/{lecture_id}/images", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def create_images(
    body: CreateImagesRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """Tạo hình AI cho các khung chờ đã chọn (COST_IMAGE_PER_SLIDE mỗi hình)."""
    # TODO(PR-PIPE-08): Gọi start_run với kind = image; gợi ý đã sửa lưu vào run_input.
    not_implemented("PR-PIPE-08", "tạo hình bằng AI")


@router.put("/{lecture_id}/slides/{slide_id}/image", response_model=LectureDetail)
async def attach_image(
    slide_id: str,
    form: Annotated[AttachImageForm, Form(media_type="multipart/form-data")],
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Gắn hình của giáo viên hoặc hình có sẵn vào slide (0 credit)."""
    # TODO(PR-PIPE-08): Đúng một trong hai trường; kiểm tra loại file thật, dung lượng; không nhận
    # URL.
    # TODO(PR-LIB-05): Cho gắn visual_element_id có sẵn trong kho.
    not_implemented("PR-PIPE-08", "thêm hình vào slide")


@router.get("/{lecture_id}/export.pptx", response_class=Response)
async def export_pptx(lecture: Lecture = Depends(get_viewable_lecture)) -> Response:
    """Tải PowerPoint 16:9 kèm ghi chú đứng lớp (0 credit)."""
    # TODO(PR-PIPE-07): Gọi PPTXExporter, trả file đính kèm.
    not_implemented("PR-PIPE-07", "tải PowerPoint")
