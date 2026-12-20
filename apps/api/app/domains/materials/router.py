import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.storage import get_storage
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import LearningMaterial
from app.domains.materials.parser import DocumentProcessor
from app.domains.materials.schemas import MaterialResponse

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
        ocr_used=m.ocr_used,
        section_count=len(m.sections_json or []),
        created_at=m.created_at,
    )


@materials_router.post("/upload", response_model=MaterialResponse, status_code=status.HTTP_201_CREATED)
async def upload_material(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MaterialResponse:
    filename = Path(file.filename or "material.txt").name
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds 25MB limit.",
        )

    processed = await DocumentProcessor().process(
        filename=filename,
        content=raw,
        content_type=file.content_type or "",
    )
    if not processed.text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not extract readable text from the uploaded file.",
        )

    material_id = uuid.uuid4()
    storage_key = f"materials/{current_user.id}/{material_id}/{filename}"
    await get_storage().upload_bytes(
        storage_key,
        raw,
        content_type=file.content_type or "application/octet-stream",
    )

    material = LearningMaterial(
        id=material_id,
        user_id=current_user.id,
        filename=filename,
        content_type=file.content_type or "application/octet-stream",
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
