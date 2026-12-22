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
    UpdateFigureRequest,
)

router = APIRouter(prefix="/lectures", tags=["Lectures: slide"])


@router.patch("/{lecture_id}/deck", response_model=LectureDetail)
async def save_deck(
    body: SaveDeckRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Lưu slide đã sửa (0 credit). Không chạy xuất file."""
    # TODO(PR-FLOW-05): Khóa theo phạm vi target_slide_ids (khi đang chạy slide_rewrite/image chỉ
    # khóa đúng slide đó); content_version cũ thì 409; lưu xong tăng số này. Máy chủ giữ media
    # theo slide_id. Slide mới do giáo viên thêm mang grounding_status = "manual"; slide đổi nội
    # dung thì teacher_edited = true, không đổi grounding_status; chỉ nút "Tôi đã kiểm tra" đặt
    # teacher_reviewed.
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
    # Worker chỉ cất bản cũ vào slide.previous_slide, không ghi đè deck_previous_json.
    not_implemented("PR-FLOW-05", "AI soạn lại slide")


@router.post("/{lecture_id}/slides/{slide_id}/restore", response_model=LectureDetail)
async def restore_slide(
    slide_id: str,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Đổi chỗ nội dung của riêng một slide với previous_slide của nó (0 credit)."""
    # TODO(PR-FLOW-05): Không ảnh hưởng các slide khác hay deck_previous_json.
    not_implemented("PR-FLOW-05", "khôi phục bản trước của slide")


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
    # TODO(PR-PIPE-14): Xóa figure cũ của slide để lần sửa sau không vẽ đè lên hình mới.
    # TODO(PR-LIB-05): Cho gắn visual_element_id có sẵn trong kho.
    not_implemented("PR-PIPE-08", "thêm hình vào slide")


@router.delete("/{lecture_id}/slides/{slide_id}/image", response_model=LectureDetail)
async def remove_image(
    slide_id: str,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Gỡ hình (hoặc hình vẽ figure) khỏi slide về lại khung chờ hình (0 credit)."""
    # TODO(PR-PIPE-08): Xóa image_key, image_source, figure của slide và tăng content_version.
    not_implemented("PR-PIPE-08", "gỡ hình khỏi slide")


@router.put("/{lecture_id}/slides/{slide_id}/figure", response_model=LectureDetail)
async def update_figure(
    slide_id: str,
    body: UpdateFigureRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Sửa thông số hình khoa học và vẽ lại ngay (0 credit), không qua lần chạy."""
    # TODO(PR-PIPE-14): AI đang ghi nội dung hoặc content_version cũ thì 409. Gọi render_figure, lưu
    # file rồi mới ghi figure, image_key, image_source = "drawn"; FigureError thì 422, giữ hình cũ.
    # Sửa figure đánh dấu lời đọc của slide đó cần xem lại (đưa vào stale_narration_slide_ids).
    not_implemented("PR-PIPE-14", "sửa hình khoa học")


@router.get("/{lecture_id}/export.pptx", response_class=Response)
async def export_pptx(lecture: Lecture = Depends(get_viewable_lecture)) -> Response:
    """Tải PowerPoint 16:9 kèm ghi chú đứng lớp (0 credit)."""
    # TODO(PR-PIPE-07): Gọi PPTXExporter, trả file đính kèm.
    not_implemented("PR-PIPE-07", "tải PowerPoint")
