"""Bước sửa slide: lưu, khôi phục, soạn lại, thêm hình, tải PowerPoint."""

import asyncio
import logging
import re
import unicodedata
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import limit_ai_run
from app.core.storage import get_private_storage
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.lectures import deck_editing, slide_images
from app.domains.lectures.access import get_owned_lecture, get_viewable_lecture
from app.domains.lectures.lecture_view import to_lecture_detail
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import (
    AttachImageForm,
    ConflictDetail,
    CreateImagesRequest,
    LectureDetail,
    LectureRun,
    RunAccepted,
    SaveDeckRequest,
    SlideSource,
    UpdateFigureRequest,
)
from app.domains.lectures.source import lesson_sections
from app.media.pptx_exporter import PPTXExporter
from app.media.slide_spec import SlideDeckSpec

PPTX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
# Tải hình song song nhưng có giới hạn, để một bài nhiều hình không chiếm hết kết nối.
IMAGE_DOWNLOADS = 6

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/lectures", tags=["Lectures: slide"])


@router.patch("/{lecture_id}/deck", response_model=LectureDetail)
async def save_deck(
    body: SaveDeckRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Lưu slide đã sửa (0 credit). Không chạy xuất file."""
    saved = await deck_editing.save_deck(db, lecture.id, body)
    return await to_lecture_detail(db, saved, owner=current_user)


@router.post("/{lecture_id}/deck/restore", response_model=LectureDetail)
async def restore_deck(
    lecture: Lecture = Depends(get_owned_lecture),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Đổi chỗ slide hiện tại với bản trước lần AI ghi đè."""
    saved = await deck_editing.restore_deck(db, lecture.id)
    return await to_lecture_detail(db, saved, owner=current_user)


@router.post(
    "/{lecture_id}/slides/{slide_id}/rewrite",
    response_model=RunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit_ai_run)],
)
async def rewrite_slide(
    slide_id: str,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """AI soạn lại một slide (COST_SLIDE_REWRITE)."""
    job = await deck_editing.request_rewrite(db, lecture, slide_id)
    return RunAccepted(job=LectureRun.model_validate(job))


@router.post("/{lecture_id}/slides/{slide_id}/restore", response_model=LectureDetail)
async def restore_slide(
    slide_id: str,
    lecture: Lecture = Depends(get_owned_lecture),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Đổi chỗ nội dung của riêng một slide với previous_slide của nó (0 credit)."""
    saved = await deck_editing.restore_slide(db, lecture.id, slide_id)
    return await to_lecture_detail(db, saved, owner=current_user)


@router.post(
    "/{lecture_id}/images",
    response_model=RunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit_ai_run)],
)
async def create_images(
    body: CreateImagesRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """Tạo hình AI cho các khung chờ đã chọn (COST_IMAGE_PER_SLIDE mỗi hình)."""
    job = await slide_images.request_images(db, lecture, body.slides)
    return RunAccepted(job=LectureRun.model_validate(job))


@router.put("/{lecture_id}/slides/{slide_id}/image", response_model=LectureDetail)
async def attach_image(
    slide_id: str,
    form: Annotated[AttachImageForm, Form(media_type="multipart/form-data")],
    lecture: Lecture = Depends(get_owned_lecture),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Gắn hình của giáo viên hoặc hình có sẵn vào slide (0 credit)."""
    # TODO(PR-LIB-05): Cho gắn visual_element_id có sẵn trong kho.
    saved = await slide_images.attach_image(db, lecture, slide_id, form)
    return await to_lecture_detail(db, saved, owner=current_user)


@router.delete("/{lecture_id}/slides/{slide_id}/image", response_model=LectureDetail)
async def remove_image(
    slide_id: str,
    lecture: Lecture = Depends(get_owned_lecture),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Gỡ hình (hoặc hình vẽ figure) khỏi slide về lại khung chờ hình (0 credit)."""
    saved = await slide_images.remove_image(db, lecture.id, slide_id)
    return await to_lecture_detail(db, saved, owner=current_user)


@router.put("/{lecture_id}/slides/{slide_id}/figure", response_model=LectureDetail)
async def update_figure(
    slide_id: str,
    body: UpdateFigureRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Sửa thông số hình khoa học và vẽ lại ngay (0 credit), không qua lần chạy."""
    saved = await slide_images.update_figure(db, lecture.id, slide_id, body)
    return await to_lecture_detail(db, saved, owner=current_user)


async def _download_slide_images(deck: SlideDeckSpec) -> dict[int, bytes]:
    """Số thứ tự slide -> ảnh. Hình không tải được thì bỏ qua, file vẫn xuất."""
    limit = asyncio.Semaphore(IMAGE_DOWNLOADS)
    images: dict[int, bytes] = {}

    async def download(number: int, key: str) -> None:
        async with limit:
            try:
                images[number] = await get_private_storage().download_bytes(key)
            except Exception:
                logger.warning("Không tải được hình %s khi xuất PowerPoint", key, exc_info=True)

    await asyncio.gather(
        *(download(slide.slide_number, slide.image_key) for slide in deck.slides if slide.image_key)
    )
    return images


def _attachment_header(title: str) -> str:
    """Content-Disposition có tên tiếng Việt, kèm tên ASCII cho trình duyệt cũ."""
    # Bỏ ký tự điều khiển (chống chèn header) và ký tự không được có trong tên file.
    name = "".join(" " if unicodedata.category(c).startswith("C") else c for c in title)
    name = " ".join(re.sub(r'[\\/:*?"<>|]', "-", name).split())[:100].strip(" .") or "bai-giang"
    plain = unicodedata.normalize("NFKD", name.replace("đ", "d").replace("Đ", "D"))
    plain = " ".join(re.sub(r"[^A-Za-z0-9 ._()-]", "", plain).split()).strip(" .") or "bai-giang"
    return f"attachment; filename=\"{plain}.pptx\"; filename*=UTF-8''{quote(name, safe='')}.pptx"


@router.get("/{lecture_id}/export.pptx", response_class=Response)
async def export_pptx(
    lecture: Lecture = Depends(get_viewable_lecture),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Tải PowerPoint 16:9 kèm ghi chú đứng lớp (0 credit)."""
    if not lecture.deck_json:
        detail = ConflictDetail(code="not_ready", message="Bài giảng chưa có slide.")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail.model_dump())
    deck = SlideDeckSpec.model_validate(lecture.deck_json)
    disposition = _attachment_header(lecture.title)
    # Đóng giao dịch đọc trước khi tải hình và dựng file, để không giữ kết nối DB.
    await db.commit()

    images = await _download_slide_images(deck)
    content = await asyncio.to_thread(PPTXExporter().export, deck, images)
    return Response(
        content, media_type=PPTX_MEDIA_TYPE, headers={"Content-Disposition": disposition}
    )


@router.get("/{lecture_id}/slides/{slide_id}/sources", response_model=list[SlideSource])
async def get_slide_sources(
    slide_id: str,
    lecture: Lecture = Depends(get_viewable_lecture),
    db: AsyncSession = Depends(get_db),
) -> list[SlideSource]:
    """Lấy các mục tài liệu gốc trong source_section_ids của slide."""
    deck = SlideDeckSpec.model_validate(lecture.deck_json) if lecture.deck_json else None
    slide = next((s for s in deck.slides if s.slide_id == slide_id), None) if deck else None
    if slide is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy slide.")
    if not slide.source_section_ids:
        return []
    wanted = set(slide.source_section_ids)
    sections = await lesson_sections(db, lecture)
    return [SlideSource.model_validate(s) for s in sections if s.section_code in wanted]
