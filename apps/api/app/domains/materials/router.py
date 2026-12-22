import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.not_implemented import not_implemented
from app.core.storage import get_storage
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import LearningMaterial
from app.domains.materials.parser import DocumentProcessor
from app.domains.materials.schemas import MaterialResponse, ReadPagesRequest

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
    if len(incoming) > 1:
        # TODO(PR-FLOW-10): Kiểm tra toàn bộ là ảnh (<= 30 ảnh, tổng <= 25MB), giữ đúng thứ tự
        # trang, OCR từng trang và gộp thành một học liệu nhiều trang.
        not_implemented("PR-FLOW-10", "gộp nhiều ảnh chụp trang sách")

    single_file = incoming[0]
    filename = Path(single_file.filename or "material.txt").name
    raw = await single_file.read()
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds 25MB limit.",
        )

    # TODO(PR-FLOW-10): PDF dài hơn OCR_MAX_PAGES thì chỉ trả page_count, chưa đọc chữ.
    # TODO(PR-PIPE-02): PDF cần OCR hơn 3 trang thì lưu file, đẩy index_material_job sang ARQ
    # rồi trả ngay indexing_status="processing".
    processed = await DocumentProcessor().process(
        filename=filename,
        content=raw,
        content_type=single_file.content_type or "",
    )
    if not processed.text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not extract readable text from the uploaded file.",
        )

    material_id = uuid.uuid4()
    # TODO(PR-FLOW-08): Lưu tài liệu gốc vào bucket riêng tư, không để tải công khai.
    storage_key = f"materials/{current_user.id}/{material_id}/{filename}"
    await get_storage().upload_bytes(
        storage_key,
        raw,
        content_type=single_file.content_type or "application/octet-stream",
    )

    material = LearningMaterial(
        id=material_id,
        user_id=current_user.id,
        filename=filename,
        content_type=single_file.content_type or "application/octet-stream",
        file_size=len(raw),
        storage_key=storage_key,
        extracted_text=processed.text,
        char_count=len(processed.text),
        page_count=processed.page_count,
        ocr_used=processed.ocr_used,
        sections_json=processed.sections,
    )
    db.add(material)
    await db.flush()

    await MaterialIndexer().index_sections(
        db,
        material=material,
        raw_sections=processed.sections,
    )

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


@materials_router.post("/{material_id}/pages", response_model=MaterialResponse)
async def read_material_pages(
    material_id: uuid.UUID,
    body: ReadPagesRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    """Đọc thêm một khoảng trang; trang đã đọc không đọc lại."""
    # TODO(PR-FLOW-10): Kiểm tra quyền sở hữu và khoảng trang (sai thì 422), đọc rồi nối mục
    # sec_XX mới, ghi pages_read.
    not_implemented("PR-FLOW-10", "chọn trang tài liệu")


@materials_router.get("/{material_id}/pages/{page}/preview", response_class=Response)
async def preview_material_page(
    material_id: uuid.UUID,
    page: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Ảnh nhỏ của một trang, để giáo viên xác nhận đúng khoảng."""
    # TODO(PR-FLOW-10): Kiểm tra quyền sở hữu rồi dựng ảnh từ file gốc.
    not_implemented("PR-FLOW-10", "xem trước trang tài liệu")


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
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Xóa tài liệu không còn bài giảng nào dùng."""
    # TODO(PR-PIPE-09): Còn bài giảng tham chiếu thì 409; không thì xóa bản ghi và file gốc.
    not_implemented("PR-PIPE-09", "xóa tài liệu")
