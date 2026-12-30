import base64
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import rate_limit
from app.core.storage import get_private_storage
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.cleanup import FileOwner, remove_files_twice
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import ConflictDetail
from app.domains.materials import indexing, isolated
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import IndexingStatus, LearningMaterial, MaterialImage
from app.domains.materials.parser import (
    IMAGE_EXTENSIONS,
    PAGED_EXTENSIONS,
    PDF_EXTENSIONS,
    DocumentProcessor,
    images_to_pdf,
    pages_in,
    pages_to_ocr,
    pdf_page_count,
    render_preview,
    render_thumbnails,
)
from app.domains.materials.reading import (
    add_images,
    append_pages,
    no_text_error,
    read_pages,
    store_images,
)
from app.domains.materials.schemas import (
    MaterialImageResponse,
    MaterialResponse,
    PageThumbnail,
    ReadPagesRequest,
)

materials_router = APIRouter(prefix="/materials", tags=["Learning Materials"])

MAX_UPLOAD_BYTES = 25 * 1024 * 1024

# Số ảnh thu nhỏ trả về mỗi lần. Web dùng cùng số này: THUMBNAIL_BATCH ở page-thumbnails.ts.
THUMBNAIL_BATCH = 12

# Đọc tài liệu tốn OCR và LLM mà miễn phí. Web tải từng file và chờ đọc xong, nên giáo viên chọn
# nhiều file liên tiếp cũng không tới một file mỗi 3 giây; script gọi dồn thì bị chặn.
limit_reading = rate_limit("material-read", max_requests=20, window_seconds=60)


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
        indexing_status=m.indexing_status,
        indexing_error=m.indexing_error,
        indexing_progress=indexing.progress(m),
        section_count=len(m.sections_json or []),
        created_at=m.created_at,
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
) -> tuple[str, str, bytes, list[bytes]]:
    """Trả (tên file, content type, nội dung cần lưu, ảnh JPEG nếu là bộ ảnh chụp)."""
    filename = Path(uploads[0].filename or "material.txt").name
    # Chỉ PDF mới đọc nền được, nên một ảnh cũng ghép thành PDF khi không OCR ngay trong request.
    is_photo = Path(filename).suffix.lower() in IMAGE_EXTENSIONS
    if len(uploads) > 1 or (is_photo and not indexing.max_sync_ocr_pages()):
        images = await _read_images(uploads)
        pdf, jpegs = await isolated.run(images_to_pdf, images)
        return Path(filename).with_suffix(".pdf").name, "application/pdf", pdf, jpegs

    raw = await uploads[0].read(MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    _check_size(len(raw))
    return filename, uploads[0].content_type or "application/octet-stream", raw, []


async def _pages_for_background(
    filename: str, content: bytes, pages: set[int], draft: dict[str, str]
) -> list[int]:
    """Các trang phải OCR nếu nhiều tới mức nên đọc nền; đọc ngay được thì trả danh sách rỗng."""
    if Path(filename).suffix.lower() not in PDF_EXTENSIONS:
        return []
    ocr_pages = await isolated.run(pages_to_ocr, content, sorted(pages))
    # Trang lần trước đã OCR xong thì lấy lại ngay, không tính.
    waiting = [page for page in ocr_pages if indexing.page_label(page) not in draft]
    return ocr_pages if len(waiting) > indexing.max_sync_ocr_pages() else []


@materials_router.post(
    "/upload",
    response_model=MaterialResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_reading)],
)
async def upload_material(
    file: UploadFile | None = File(default=None),
    files: list[UploadFile] | None = File(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Tải 1 tài liệu hoặc 1..30 ảnh chụp trang sách (gộp thành học liệu nhiều trang).

    Phải OCR nhiều trang thì chỉ lưu file rồi trả ngay với indexing_status = "processing".
    """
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

    filename, content_type, data, photos = await _read_upload(incoming)
    material_id = uuid.uuid4()
    storage_key = f"materials/{current_user.id}/{material_id}/{filename}"

    if Path(filename).suffix.lower() in PDF_EXTENSIONS:
        page_count = await isolated.run(pdf_page_count, data)
        pages = set(range(1, page_count + 1)) if page_count <= settings.OCR_MAX_PAGES else set()
        if ocr_pages := await _pages_for_background(filename, data, pages, draft={}):
            await get_private_storage().upload_bytes(storage_key, data, content_type=content_type)
            material = LearningMaterial(
                id=material_id,
                user_id=current_user.id,
                filename=filename,
                content_type=content_type,
                file_size=len(data),
                storage_key=storage_key,
                page_count=page_count,
            )
            indexing.begin(material, page_start=1, page_end=page_count, ocr_pages=ocr_pages)
            db.add(material)
            await db.commit()
            await indexing.enqueue(db, material)
            return _to_response(material)

    processor = DocumentProcessor()
    if photos:
        processed = await processor.process_images(photos)
    else:
        processed = await processor.process(
            filename=filename, content=data, content_type=content_type
        )
    if not processed.text and not processed.needs_page_range:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not extract readable text from the uploaded file.",
        )
    indexer = MaterialIndexer()
    sections = await indexer.describe_sections(processed.sections)
    await get_private_storage().upload_bytes(storage_key, data, content_type=content_type)
    images = await store_images(current_user.id, material_id, processed.images)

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
    add_images(db, material, images, nodes)

    await db.commit()
    await db.refresh(material)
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


def _while_processing(material: LearningMaterial, body: ReadPagesRequest) -> MaterialResponse:
    """Đang đọc nền đúng các trang này (bấm hai lần, mở hai tab) thì coi như đã nhận."""
    request = material.indexing_request
    if request["page_start"] <= body.page_start and body.page_end <= request["page_end"]:
        return _to_response(material)
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"Hệ thống đang đọc trang {request['page_start']}–{request['page_end']} của tài "
        "liệu này. Bạn đợi đọc xong rồi chọn thêm trang.",
    )


@materials_router.post(
    "/{material_id}/pages",
    response_model=MaterialResponse,
    dependencies=[Depends(limit_reading)],
)
async def read_material_pages(
    material_id: uuid.UUID,
    body: ReadPagesRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Đọc thêm một khoảng trang, hoặc đọc lại sau khi lỗi; trang đã đọc không đọc lại.

    Còn nhiều trang phải OCR thì đọc nền và trả ngay với indexing_status = "processing".
    """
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
    if material.indexing_status == IndexingStatus.PROCESSING:
        return _while_processing(material, body)
    # Không giữ phiên DB trong lúc OCR và gọi LLM.
    await db.commit()

    content = await get_private_storage().download_bytes(material.storage_key)
    if ocr_pages := await _pages_for_background(
        material.filename, content, missing, material.ocr_draft
    ):
        material = await _get_owned(db, material_id, current_user.id, lock=True)
        if material.indexing_status == IndexingStatus.PROCESSING:  # yêu cầu cùng lúc vào trước
            await db.commit()
            return _while_processing(material, body)
        indexing.begin(
            material, page_start=body.page_start, page_end=body.page_end, ocr_pages=ocr_pages
        )
        await db.commit()
        await indexing.enqueue(db, material)
        return _to_response(material)

    processor = DocumentProcessor(indexing.DraftOCR(material.ocr_draft))
    found = await read_pages(processor, material, content, missing)
    if not found.sections and missing == requested:
        raise no_text_error()
    described = await MaterialIndexer().describe_sections(found.sections)
    images = await store_images(current_user.id, material_id, found.images)

    material = await _get_owned(db, material_id, current_user.id, lock=True)
    await append_pages(
        db, material, pages=missing, sections=described, ocr_used=found.ocr_used, images=images
    )
    if material.indexing_status == IndexingStatus.FAILED:
        indexing.finish(material, missing)
    await db.commit()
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
    image = await isolated.run(
        render_preview, filename=material.filename, content=content, page=page
    )
    return Response(content=image, media_type="image/jpeg", headers={"Cache-Control": "private"})


@materials_router.get("/{material_id}/thumbnails", response_model=list[PageThumbnail])
async def list_page_thumbnails(
    material_id: uuid.UUID,
    response: Response,
    page_start: int = Query(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[PageThumbnail]:
    """Ảnh thu nhỏ của tối đa 12 trang liền nhau, vẽ một lượt để chỉ phải tải file một lần."""
    material = await _get_owned(db, material_id, current_user.id)
    if Path(material.filename).suffix.lower() not in PDF_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Chỉ có ảnh thu nhỏ cho file PDF.",
        )
    if page_start > material.page_count:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tài liệu chỉ có {material.page_count} trang.",
        )
    last = min(page_start + THUMBNAIL_BATCH - 1, material.page_count)
    await db.commit()
    content = await get_private_storage().download_bytes(material.storage_key)
    images = await isolated.run(render_thumbnails, content, page_start, last)
    response.headers["Cache-Control"] = "private, max-age=3600"
    return [
        PageThumbnail(
            page=page,
            image=image and f"data:image/jpeg;base64,{base64.b64encode(image).decode()}",
        )
        for page, image in enumerate(images, start=page_start)
    ]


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
    images = sorted(
        await db.scalars(select(MaterialImage).where(MaterialImage.material_id == material.id)),
        key=_image_order,
    )
    urls = await get_private_storage().get_signed_urls(image.storage_key for image in images)
    return [
        MaterialImageResponse(
            id=image.id,
            material_id=image.material_id,
            section_code=image.section_code,
            page_label=image.page_label,
            image_url=urls[image.storage_key],
            width=image.width,
            height=image.height,
        )
        for image in images
    ]


@materials_router.get("/{material_id}", response_model=MaterialResponse)
async def get_material(
    material_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Chi tiết và trạng thái đọc của một tài liệu."""
    return _to_response(await _get_owned(db, material_id, current_user.id))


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
