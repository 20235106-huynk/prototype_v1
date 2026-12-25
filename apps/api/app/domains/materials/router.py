import asyncio
import hashlib
import uuid
from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.not_implemented import not_implemented
from app.core.storage import get_private_storage, get_storage
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.cleanup import FileOwner, remove_files_twice
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import ConflictDetail
from app.domains.materials import images as material_images
from app.domains.materials.images import ExtractedImage, nearest_section
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import LearningMaterial, MaterialImage, MaterialSection
from app.domains.materials.parser import (
    IMAGE_EXTENSIONS,
    PAGED_EXTENSIONS,
    PDF_EXTENSIONS,
    DocumentProcessor,
    ProcessedMaterial,
    images_to_pdf,
    inherit_headings,
    pages_in,
    render_preview,
    to_ranges,
)
from app.domains.materials.schemas import (
    MaterialImageResponse,
    MaterialResponse,
    ReadPagesRequest,
)

materials_router = APIRouter(prefix="/materials", tags=["Learning Materials"])

MAX_UPLOAD_BYTES = 25 * 1024 * 1024


def _to_response(m: LearningMaterial) -> MaterialResponse:
    return MaterialResponse(
        id=m.id,
        filename=m.filename,
        content_type=m.content_type,
        file_size=m.file_size,
        char_count=m.char_count,
        page_count=m.page_count,
        pages_read=m.pages_read or [],
        ocr_used=m.ocr_used,
        section_count=len(m.sections_json or []),
        created_at=m.created_at,
    )


async def _store_images(
    user_id: uuid.UUID, material_id: uuid.UUID, images: list[ExtractedImage]
) -> dict[str, ExtractedImage]:
    """Tải hình lên trước khi khóa DB. Khóa theo nội dung nên tải lại chỉ ghi đè chính nó."""
    stored: dict[str, ExtractedImage] = {}
    for image in images:
        digest = hashlib.sha256(image.data).hexdigest()[:16]
        key = f"materials/{user_id}/{material_id}/images/{digest}.png"
        if key not in stored:
            await get_storage().upload_bytes(key, image.data, content_type="image/png")
            stored[key] = image
    return stored


def _add_images(
    db: AsyncSession,
    material: LearningMaterial,
    images: dict[str, ExtractedImage],
    sections: list[MaterialSection],
) -> None:
    label = "Slide" if Path(material.filename).suffix.lower() == ".pptx" else "Page"
    for key, image in images.items():
        db.add(
            MaterialImage(
                material_id=material.id,
                section_code=nearest_section(image, sections),
                page_label=f"{label} {image.page}" if image.page else "",
                storage_key=key,
                width=image.width,
                height=image.height,
            )
        )


def _check_size(size: int) -> None:
    if size > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Dung lượng tải lên vượt quá 25 MB.",
        )


async def _read_images(uploads: list[UploadFile]) -> list[bytes]:
    """Kiểm tra bộ ảnh rồi đọc lần lượt, dừng ngay khi tổng dung lượng vượt giới hạn."""
    if any(Path(u.filename or "").suffix.lower() not in IMAGE_EXTENSIONS for u in uploads):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Khi tải nhiều file cùng lúc, tất cả phải là ảnh (.png, .jpg, .jpeg, .webp).",
        )
    if len(uploads) > settings.OCR_MAX_PAGES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Mỗi lần chỉ gộp được tối đa {settings.OCR_MAX_PAGES} ảnh.",
        )
    images: list[bytes] = []
    total = 0
    for upload in uploads:
        data = await upload.read(MAX_UPLOAD_BYTES - total + 1)
        total += len(data)
        _check_size(total)
        images.append(data)
    return images


async def _read_upload(
    uploads: list[UploadFile],
) -> tuple[str, str, bytes, ProcessedMaterial]:
    """Trả (tên file, content type, nội dung cần lưu, kết quả đọc chữ)."""
    filename = Path(uploads[0].filename or "material.txt").name
    processor = DocumentProcessor()
    if len(uploads) > 1:
        images = await _read_images(uploads)
        pdf, jpegs = await asyncio.to_thread(images_to_pdf, images)
        processed = await processor.process_images(jpegs)
        return Path(filename).with_suffix(".pdf").name, "application/pdf", pdf, processed

    raw = await uploads[0].read(MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    _check_size(len(raw))
    content_type = uploads[0].content_type or ""
    # TODO(PR-PIPE-02): PDF cần OCR hơn 3 trang thì lưu file, đẩy index_material_job sang ARQ
    # rồi trả ngay indexing_status="processing".
    processed = await processor.process(filename=filename, content=raw, content_type=content_type)
    return filename, content_type or "application/octet-stream", raw, processed


@materials_router.post("/upload", response_model=MaterialResponse, status_code=status.HTTP_201_CREATED)
async def upload_material(
    file: UploadFile | None = File(default=None),
    files: list[UploadFile] | None = File(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Tải 1 tài liệu hoặc 1..30 ảnh chụp trang sách (gộp thành học liệu nhiều trang)."""
    incoming = [item for item in (files or []) if item]
    if file is not None:
        incoming.insert(0, file)
    if not incoming:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vui lòng chọn ít nhất một file để tải lên.",
        )
    # Trả kết nối DB về pool trước khi chờ OCR và LLM.
    await db.commit()

    filename, content_type, data, processed = await _read_upload(incoming)
    if not processed.text and not processed.needs_page_range:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not extract readable text from the uploaded file.",
        )
    indexer = MaterialIndexer()
    sections = await indexer.describe_sections(processed.sections)

    material_id = uuid.uuid4()
    storage_key = f"materials/{current_user.id}/{material_id}/{filename}"
    await get_private_storage().upload_bytes(storage_key, data, content_type=content_type)

    images = await _store_images(current_user.id, material_id, processed.images)

    material = LearningMaterial(
        id=material_id,
        user_id=current_user.id,
        filename=filename,
        content_type=content_type,
        file_size=len(data),
        storage_key=storage_key,
        extracted_text=processed.text,
        char_count=len(processed.text),
        page_count=processed.page_count,
        pages_read=processed.pages_read,
        ocr_used=processed.ocr_used,
        sections_json=processed.sections,
    )
    db.add(material)
    await db.flush()
    nodes = await indexer.add_sections(db, material=material, sections=sections)
    _add_images(db, material, images, nodes)

    await db.commit()
    await db.refresh(material)
    # TODO(PR-AI-05): Đánh thức sớm GPU bằng BackgroundTasks (prewarm_endpoints_background),
    # để lỗi ping không ảnh hưởng tới việc tải lên.
    return _to_response(material)


@materials_router.get("", response_model=list[MaterialResponse])
async def list_materials(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MaterialResponse]:
    result = await db.execute(
        select(LearningMaterial)
        .where(LearningMaterial.user_id == current_user.id)
        .order_by(LearningMaterial.created_at.desc())
        .limit(50)
    )
    return [_to_response(m) for m in result.scalars().all()]


async def _get_owned(
    db: AsyncSession, material_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = False
) -> LearningMaterial:
    query = select(LearningMaterial).where(
        LearningMaterial.id == material_id, LearningMaterial.user_id == user_id
    )
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    material = await db.scalar(query)
    if material is None:
        # Của người khác cũng trả 404 để không lộ là tài liệu có tồn tại.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài liệu."
        )
    return material


def _check_range(material: LearningMaterial, body: ReadPagesRequest) -> None:
    error = None
    if Path(material.filename).suffix.lower() not in PAGED_EXTENSIONS:
        error = "Loại file này không chia trang, hệ thống đã đọc cả file."
    elif body.page_start > body.page_end:
        error = "Trang đầu phải nhỏ hơn hoặc bằng trang cuối."
    elif body.page_end > material.page_count:
        error = f"Tài liệu chỉ có {material.page_count} trang."
    elif body.page_end - body.page_start + 1 > settings.OCR_MAX_PAGES:
        error = f"Mỗi lần chỉ đọc được tối đa {settings.OCR_MAX_PAGES} trang."
    if error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=error)


async def _append_pages(
    db: AsyncSession,
    *,
    material_id: uuid.UUID,
    user_id: uuid.UUID,
    pages: set[int],
    sections: list[dict[str, Any]],
    ocr_used: bool,
    images: dict[str, ExtractedImage],
) -> LearningMaterial:
    """Khóa học liệu rồi nối các mục vừa đọc; mã sec_XX cũ không đổi."""
    indexer = MaterialIndexer()
    material = await _get_owned(db, material_id, user_id, lock=True)
    already_read = pages_in(material.pages_read or [])
    new_pages = pages - already_read

    # Yêu cầu song song có thể vừa đọc mất một phần: bỏ các mục đụng vào trang đó.
    fresh: list[dict[str, Any]] = []
    for sec in sections:
        covered = set(range(sec["page_start"], sec["page_end"] + 1))
        if covered <= pages - already_read:
            fresh.append(sec)
        else:
            new_pages -= covered

    existing = await indexer.list_sections(db, material.id)
    last_headings = {s.page_end: s.heading for s in existing if s.page_end is not None}
    inherit_headings(fresh, last_headings)
    next_index = max((s.section_index for s in existing), default=0) + 1
    nodes = await indexer.add_sections(
        db, material=material, sections=fresh, first_index=next_index
    )

    # Đang giữ khóa nên thấy đủ hình mà yêu cầu song song đã ghi.
    saved = set(
        await db.scalars(
            select(MaterialImage.storage_key).where(MaterialImage.material_id == material.id)
        )
    )
    room = max(0, material_images.MAX_IMAGES - len(saved))
    new_images = [(key, image) for key, image in images.items() if key not in saved]
    _add_images(db, material, dict(new_images[:room]), nodes)

    ordered = await indexer.list_sections(db, material.id)
    material.sections_json = [
        {
            "index": s.section_index,
            "heading": s.heading,
            "content": s.content,
            "char_count": s.char_count,
            "page_start": s.page_start,
            "page_end": s.page_end,
            "page_label": s.page_label,
        }
        for s in ordered
    ]
    material.extracted_text = "\n\n".join(s.content for s in ordered)
    material.char_count = len(material.extracted_text)
    material.ocr_used = material.ocr_used or ocr_used
    material.pages_read = to_ranges(already_read | new_pages)
    await db.commit()
    return material


@materials_router.post("/{material_id}/pages", response_model=MaterialResponse)
async def read_material_pages(
    material_id: uuid.UUID,
    body: ReadPagesRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Đọc thêm một khoảng trang; trang đã đọc không đọc lại."""
    material = await _get_owned(db, material_id, current_user.id)
    _check_range(material, body)
    if material.sections_json and not material.pages_read:
        # Tài liệu tải lên trước khi có pages_read: đã đọc cả file, đọc nữa là sinh mục trùng.
        # Quy tắc này cũng nằm ở _missing_pages (lectures/runs.py) và page-range.ts của web.
        return _to_response(material)
    requested = set(range(body.page_start, body.page_end + 1))
    missing = requested - pages_in(material.pages_read or [])
    if not missing:
        return _to_response(material)
    # Không giữ phiên DB trong lúc OCR và gọi LLM.
    await db.commit()

    content = await get_private_storage().download_bytes(material.storage_key)
    processor = DocumentProcessor()
    sections: list[dict[str, Any]] = []
    ocr_used = False
    found: list[ExtractedImage] = []
    for run in to_ranges(missing):
        processed = await processor.process(
            filename=material.filename,
            content=content,
            content_type=material.content_type,
            page_range=(run["page_start"], run["page_end"]),
        )
        sections.extend(processed.sections)
        found.extend(processed.images)
        ocr_used = ocr_used or processed.ocr_used

    if not sections and missing == requested:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Không đọc được chữ nào trong khoảng trang này. Vui lòng chọn trang khác.",
        )
    described = await MaterialIndexer().describe_sections(sections)
    images = await _store_images(current_user.id, material_id, found)
    material = await _append_pages(
        db,
        material_id=material_id,
        user_id=current_user.id,
        pages=missing,
        sections=described,
        ocr_used=ocr_used,
        images=images,
    )
    return _to_response(material)


@materials_router.get("/{material_id}/pages/{page}/preview", response_class=Response)
async def preview_material_page(
    material_id: uuid.UUID,
    page: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Ảnh nhỏ của một trang, để giáo viên xác nhận đúng khoảng."""
    material = await _get_owned(db, material_id, current_user.id)
    if Path(material.filename).suffix.lower() not in PDF_EXTENSIONS | IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Loại file này không xem trước được. Chỉ xem trước được PDF và ảnh.",
        )
    if not 1 <= page <= material.page_count:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tài liệu chỉ có {material.page_count} trang.",
        )
    await db.commit()
    content = await get_private_storage().download_bytes(material.storage_key)
    image = await asyncio.to_thread(
        render_preview, filename=material.filename, content=content, page=page
    )
    return Response(content=image, media_type="image/jpeg", headers={"Cache-Control": "private"})


def _image_order(image: MaterialImage) -> tuple[int, int, str]:
    # Nhãn là chữ ("Page 10" đứng trước "Page 2") nên phải sắp theo số.
    page = image.page_label.rpartition(" ")[2]
    section = image.section_code.rpartition("_")[2]
    return int(page or 0), int(section or 0), image.storage_key


@materials_router.get("/{material_id}/images", response_model=list[MaterialImageResponse])
async def list_material_images(
    material_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MaterialImageResponse]:
    """Hình gốc lấy từ tài liệu, để giáo viên chọn đưa lên slide."""
    material = await _get_owned(db, material_id, current_user.id)
    images = await db.scalars(
        select(MaterialImage).where(MaterialImage.material_id == material.id)
    )
    return [
        MaterialImageResponse(
            id=image.id,
            material_id=image.material_id,
            section_code=image.section_code,
            page_label=image.page_label,
            image_url=get_storage().get_public_url(image.storage_key),
            width=image.width,
            height=image.height,
        )
        for image in sorted(images, key=_image_order)
    ]


@materials_router.get("/{material_id}", response_model=MaterialResponse)
async def get_material(
    material_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Chi tiết và trạng thái đọc của một tài liệu."""
    # TODO(PR-PIPE-02): Kiểm tra quyền sở hữu; trả kèm indexing_status.
    not_implemented("PR-PIPE-02", "xem chi tiết tài liệu")


@materials_router.delete("/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_material(
    material_id: uuid.UUID,
    background: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Xóa tài liệu không còn bài giảng nào dùng."""
    # Khóa rồi mới đếm: bài đang được tạo với tài liệu này cũng giữ khóa (get_own_material).
    await _get_owned(db, material_id, current_user.id, lock=True)
    lectures = await db.scalar(
        select(func.count()).select_from(Lecture).where(Lecture.material_id == material_id)
    )
    if lectures:
        detail = ConflictDetail(
            code="material_in_use",
            message=f"Còn {lectures} bài giảng dùng tài liệu này. Hãy xóa hoặc đổi tài liệu của "
            "các bài đó trước.",
        )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail.model_dump())
    user_id = current_user.id
    await db.execute(delete(LearningMaterial).where(LearningMaterial.id == material_id))
    await db.commit()
    background.add_task(remove_files_twice, FileOwner.MATERIAL, material_id, user_id)
