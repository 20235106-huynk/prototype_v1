"""Hình của slide: tạo bằng AI, tải lên, hình trong tài liệu, hình vẽ từ thông số, gỡ hình.

File ảnh cũ không xóa ở đây vì bản slide trước và previous_slide có thể còn dùng; xóa bài thì cả
thư mục của bài được dọn (app/domains/cleanup.py).
"""

import asyncio
import hashlib
import io
import mimetypes
import re
from collections.abc import Awaitable, Callable
from pathlib import PurePosixPath
from uuid import UUID

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.storage import get_private_storage
from app.domains.elements.service import ELEMENT_NOT_FOUND, count_use, usable_element
from app.domains.lectures.editing import ensure_slides_unlocked, invalid, lock_for_edit
from app.domains.lectures.models import Lecture, LectureJob, RunKind
from app.domains.lectures.runs import conflict, start_run
from app.domains.lectures.schemas import AttachImageForm, ImageRequestItem, UpdateFigureRequest
from app.domains.lectures.source_images import LAYOUTS_WITHOUT_IMAGE
from app.domains.materials.images import MAX_JPEG_PHOTO_PIXELS, MAX_PIXELS
from app.domains.materials.models import LearningMaterial, MaterialImage
from app.media.figures import Figure, FigureError, figure_file_name, render_figure
from app.media.slide_spec import SlideDeckSpec, SlideSpec

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_EDGE = 2400
NO_IMAGE_SPACE = "Bố cục của slide này không hiện hình, hãy đổi bố cục trước."


def normalize_image(data: bytes, *, as_png: bool = False) -> tuple[bytes, str]:
    """Kiểm tra là ảnh thật rồi lưu lại thành ảnh mới không metadata. Trả (bytes, đuôi file)."""
    try:
        image = Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"])
        # Ảnh điện thoại nhiều khung được Pillow gọi là MPO.
        is_jpeg = image.format in ("JPEG", "MPO")
        # Chặn trước khi giải nén: file nhỏ vẫn có thể bung ra chiếm hết RAM. JPEG được mức cao hơn
        # cho ảnh điện thoại 50 MP, 64 MP; WEBP cỡ đó tốn hơn 1 GB RAM.
        if image.width * image.height > (MAX_JPEG_PHOTO_PIXELS if is_jpeg else MAX_PIXELS):
            raise invalid(
                f"Ảnh quá lớn. JPEG tối đa {MAX_JPEG_PHOTO_PIXELS // 1_000_000} triệu điểm ảnh, "
                f"PNG và WEBP tối đa {MAX_PIXELS // 1_000_000} triệu."
            )
        keep_jpeg = is_jpeg and not as_png
        # Ảnh lớn tốn 4 byte RAM mỗi điểm ảnh cho mỗi bản, nên không giữ bản thừa: JPEG giải mã
        # luôn ở cỡ nhỏ (định dạng khác bỏ qua draft), xoay tại chỗ, chỉ đổi kiểu màu khi cần.
        image.draft(None, (MAX_EDGE, MAX_EDGE))
        ImageOps.exif_transpose(image, in_place=True)
        mode = "RGBA" if image.has_transparency_data else "RGB"
        if image.mode != mode:
            image = image.convert(mode)
    except HTTPException:
        raise
    except Exception as error:
        raise invalid("File không phải ảnh PNG, JPEG, WEBP đọc được.") from error

    image.thumbnail((MAX_EDGE, MAX_EDGE))
    # Pillow tự ghi lại EXIF, ICC còn nằm trong info.
    image.info.clear()
    buffer = io.BytesIO()
    if keep_jpeg:
        image.save(buffer, format="JPEG", quality=90)
        return buffer.getvalue(), "jpg"
    image.save(buffer, format="PNG")
    return buffer.getvalue(), "png"


def _image_key(lecture_id: UUID, slide_id: str, content: bytes, extension: str) -> str:
    """Khóa trong thư mục của bài. Tên có hash để trình duyệt không dùng ảnh cũ."""
    # slide_id có thể do client đặt, không được thành đường dẫn.
    name = re.sub(r"[^A-Za-z0-9_-]", "_", slide_id)
    digest = hashlib.sha256(content).hexdigest()[:12]
    return f"lectures/{lecture_id}/visuals/{name}-{digest}.{extension}"


async def save_slide_image(lecture_id: UUID, slide_id: str, data: bytes, extension: str) -> str:
    key = _image_key(lecture_id, slide_id, data, extension)
    content_type = mimetypes.types_map.get(f".{extension}", "application/octet-stream")
    return await get_private_storage().upload_bytes(key, data, content_type=content_type)


async def copy_element_image(lecture_id: UUID, slide_id: str, storage_key: str) -> str:
    """Chép hình từ kho sang thư mục của bài để dọn kho không làm bài mất hình."""
    extension = PurePosixPath(storage_key).suffix.lstrip(".").lower() or "png"
    target = _image_key(lecture_id, slide_id, storage_key.encode(), extension)
    return await get_private_storage().copy_key(storage_key, target)


async def draw_figure(lecture_id: UUID, figure: Figure) -> str:
    """Vẽ và lưu hình khoa học. Không vẽ được thì FigureError. Tên file là hash thông số."""
    png = await render_figure(figure)
    key = f"lectures/{lecture_id}/visuals/{figure_file_name(figure)}"
    return await get_private_storage().upload_bytes(key, png, content_type="image/png")


def set_drawn_figure(slide: SlideSpec, figure: Figure, key: str) -> None:
    slide.figure, slide.image_key, slide.image_source = figure, key, "drawn"
    slide.visual_element_id = None


def find_slide(deck: SlideDeckSpec | None, slide_id: str) -> SlideSpec:
    slide = next((s for s in deck.slides if s.slide_id == slide_id), None) if deck else None
    if slide is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy slide.")
    return slide


def deck_of(lecture: Lecture) -> SlideDeckSpec | None:
    return SlideDeckSpec.model_validate(lecture.deck_json) if lecture.deck_json else None


async def request_images(
    db: AsyncSession, lecture: Lecture, items: list[ImageRequestItem]
) -> LectureJob:
    """Mở lần chạy tạo hình AI, thu COST_IMAGE_PER_SLIDE cho mỗi slide."""
    if not settings.IMAGE_GEN_ENABLED:
        raise conflict("not_ready", "Tính năng tạo hình AI hiện đang tạm tắt.")
    deck = deck_of(lecture)
    if deck is None:
        raise conflict("not_ready", "Bài giảng chưa có slide.")
    prompts: dict[str, str] = {}
    kinds: dict[str, str] = {}
    for item in items:
        slide = find_slide(deck, item.slide_id)
        if slide.layout in LAYOUTS_WITHOUT_IMAGE:
            raise invalid(NO_IMAGE_SPACE)
        edited = (item.image_prompt or "").strip()
        prompts[slide.slide_id] = edited or slide.image_prompt or slide.image_hint or slide.title
        if item.kind != "scene":
            kinds[slide.slide_id] = item.kind
    run_input: dict[str, object] = {"prompts": prompts}
    if kinds:
        run_input["kinds"] = kinds
    return await start_run(
        db,
        lecture_id=lecture.id,
        kind=RunKind.IMAGE,
        target_slide_ids=list(prompts),
        run_input=run_input,
    )


async def _read_upload(file: UploadFile) -> tuple[bytes, str]:
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise invalid("Ảnh tối đa 10 MB.")
    return await asyncio.to_thread(normalize_image, data)


async def _own_material_image_key(db: AsyncSession, image_id: UUID, user_id: UUID) -> str:
    key = await db.scalar(
        select(MaterialImage.storage_key)
        .join(LearningMaterial)
        .where(MaterialImage.id == image_id, LearningMaterial.user_id == user_id)
    )
    if key is None:
        raise _material_image_not_found()
    return key


def _material_image_not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy hình trong tài liệu."
    )


async def attach_image(
    db: AsyncSession, lecture: Lecture, slide_id: str, form: AttachImageForm
) -> Lecture:
    """Gắn hình của giáo viên, hình trong tài liệu hoặc hình từ kho vào slide."""
    if find_slide(deck_of(lecture), slide_id).layout in LAYOUTS_WITHOUT_IMAGE:
        raise invalid(NO_IMAGE_SPACE)
    element_id: UUID | None = None
    if form.file is not None:
        source, source_key = "teacher", None
        data, extension = await _read_upload(form.file)
    elif form.material_image_id is not None:
        source = "material"
        source_key = await _own_material_image_key(db, form.material_image_id, lecture.user_id)
    else:
        element = await usable_element(db, form.element_id)
        source, source_key, element_id = "ai", element.storage_key, element.id
    # Đóng giao dịch đọc để không giữ kết nối trong lúc chờ kho file.
    await db.commit()
    if element_id is not None:
        try:
            key = await copy_element_image(lecture.id, slide_id, source_key)
        except FileNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=ELEMENT_NOT_FOUND
            ) from error
    elif source_key is not None:
        # Chép sang thư mục bài để xóa học liệu không làm mất hình trên slide.
        extension = PurePosixPath(source_key).suffix.lstrip(".").lower() or "png"
        key = _image_key(lecture.id, slide_id, source_key.encode(), extension)
        try:
            await get_private_storage().copy_key(source_key, key)
        except FileNotFoundError as error:
            # Tài liệu vừa bị xóa ở tab khác.
            raise _material_image_not_found() from error
    else:
        key = await save_slide_image(lecture.id, slide_id, data, extension)

    def apply(slide: SlideSpec) -> None:
        if slide.layout in LAYOUTS_WITHOUT_IMAGE:
            raise invalid(NO_IMAGE_SPACE)
        slide.image_key, slide.image_source, slide.figure = key, source, None
        slide.visual_element_id = str(element_id) if element_id is not None else None

    async def after_apply() -> None:
        if element_id is not None:
            await count_use(db, element_id)

    return await _edit_slide(db, lecture.id, slide_id, apply, after_apply=after_apply)


async def remove_image(db: AsyncSession, lecture_id: UUID, slide_id: str) -> Lecture:
    """Gỡ hình, slide trở lại khung chờ."""

    return await _edit_slide(db, lecture_id, slide_id, _clear_image)


def _figure_invalid(message: str) -> HTTPException:
    """422 cùng dạng với lỗi kiểm tra của FastAPI, để web chỉ đúng trường figure."""
    error = {"type": "value_error", "loc": ["body", "figure"], "msg": message}
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=[error])


def _check_shows_image(slide: SlideSpec) -> None:
    if slide.layout in LAYOUTS_WITHOUT_IMAGE:
        raise _figure_invalid(NO_IMAGE_SPACE)


async def update_figure(
    db: AsyncSession, lecture_id: UUID, slide_id: str, body: UpdateFigureRequest
) -> Lecture:
    """Vẽ lại hình theo thông số mới (0 credit). Không giữ khóa dòng trong lúc vẽ."""
    lecture = await lock_for_edit(db, lecture_id, content_version=body.content_version)
    ensure_slides_unlocked(lecture, {slide_id})
    _check_shows_image(find_slide(deck_of(lecture), slide_id))
    await db.commit()
    try:
        key = await draw_figure(lecture_id, body.figure)
    except FigureError as error:
        raise _figure_invalid(str(error)) from error

    def apply(slide: SlideSpec) -> None:
        set_drawn_figure(slide, body.figure, key)
        slide.teacher_edited = True

    # Kiểm tra lại phiên bản và khóa: bài có thể đã đổi trong lúc vẽ.
    return await _edit_slide(db, lecture_id, slide_id, apply, content_version=body.content_version)


def _clear_image(slide: SlideSpec) -> None:
    slide.image_key = slide.image_source = slide.figure = slide.visual_element_id = None
    if not (slide.image_prompt or slide.image_hint):
        slide.image_hint = slide.title


async def copy_deck_images(deck: SlideDeckSpec, lecture_id: UUID) -> None:
    """Chép hình sang thư mục của bài `lecture_id`, đổi khóa trong deck. Mất file thì bỏ hình."""
    # Nhiều slide có thể dùng chung một file: chỉ chép một lần.
    copied: dict[str, str | None] = {}
    for slide in deck.slides:
        source = slide.image_key
        if not source:
            continue
        if source not in copied:
            extension = PurePosixPath(source).suffix.lstrip(".").lower() or "png"
            # Tên có hash của khóa nguồn nên hai file nguồn không đè lên nhau.
            target = _image_key(lecture_id, slide.slide_id, source.encode(), extension)
            try:
                copied[source] = await get_private_storage().copy_key(source, target)
            except FileNotFoundError:
                copied[source] = None
        if copied[source]:
            slide.image_key = copied[source]
        else:
            _clear_image(slide)


async def _edit_slide(
    db: AsyncSession,
    lecture_id: UUID,
    slide_id: str,
    apply: Callable[[SlideSpec], None],
    *,
    content_version: int | None = None,
    after_apply: Callable[[], Awaitable[None]] | None = None,
) -> Lecture:
    lecture = await lock_for_edit(db, lecture_id, content_version=content_version)
    ensure_slides_unlocked(lecture, {slide_id})
    deck = deck_of(lecture)
    apply(find_slide(deck, slide_id))
    lecture.deck_json = deck.model_dump(mode="json")
    lecture.content_version += 1
    if after_apply is not None:
        await after_apply()
    await db.commit()
    return lecture
