"""Gói môn học: danh sách, AI gợi ý bản nháp, tạo, sửa, xóa gói riêng."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import rate_limit
from app.domains.auth.deps import get_current_user, get_optional_user
from app.domains.auth.models import User, UserRole
from app.domains.credits.models import CreditTransactionType
from app.domains.credits.service import CreditService
from app.domains.lectures.models import CustomSubjectPack
from app.domains.lectures.pack_assistant import PackAssistantService
from app.domains.lectures.packs import (
    BUILTIN_SUBJECT_PACKS,
    SubjectPack,
    build_pack_slug,
    custom_record_to_pack,
    find_subject_pack,
    list_available_packs,
    publish_pack,
)
from app.domains.lectures.schemas import (
    GeneratePackDraftRequest,
    SaveCustomPackRequest,
    SubjectPackDraft,
    SubjectPackResponse,
)
from app.ports.registry import installed

packs_router = APIRouter(prefix="/packs", tags=["Subject Packs"])


def _pack_to_response(pack: SubjectPack, current_user: User | None) -> SubjectPackResponse:
    is_owned = bool(
        current_user is not None
        and pack.source == "custom"
        and (pack.owner_id == current_user.id or current_user.role == UserRole.ADMIN)
    )
    module = installed().subjects.get(pack.id)
    manifest = module.manifest if module is not None else None
    return SubjectPackResponse(
        id=pack.id,
        name=pack.name,
        description=pack.description,
        pedagogical_framework=pack.pedagogical_framework,
        competency_standards=pack.competency_standards,
        slide_blueprint_rules=pack.slide_blueprint_rules,
        teacher_style_guidelines=pack.teacher_style_guidelines,
        preferred_layouts=pack.preferred_layouts,
        critic_rubric=pack.critic_rubric,
        default_theme_name=pack.default_theme.name,
        preferred_elements=pack.preferred_elements,
        visual_style_prompt=pack.visual_style_prompt,
        background_motif=pack.background_motif,
        standards=pack.standards,
        lesson_types=list(manifest.lesson_types) if manifest else [],
        options=list(manifest.options) if manifest else [],
        source=pack.source,
        is_public=pack.is_public,
        is_owned=is_owned,
    )


@packs_router.get("", response_model=list[SubjectPackResponse])
async def get_packs(
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> list[SubjectPackResponse]:
    packs = await list_available_packs(
        db,
        user_id=current_user.id if current_user else None,
    )
    return [_pack_to_response(p, current_user) for p in packs]


@packs_router.post(
    "/generate-draft",
    response_model=SubjectPackDraft,
    dependencies=[Depends(rate_limit("pack-draft", max_requests=8, window_seconds=60))],
)
async def generate_pack_draft(
    body: GeneratePackDraftRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SubjectPackDraft:
    if settings.COST_PACK_ASSISTANT > 0:
        await CreditService.adjust_credits(
            db,
            user_id=current_user.id,
            amount=-abs(settings.COST_PACK_ASSISTANT),
            tx_type=CreditTransactionType.JOB_CHARGE,
            description=f"AI Subject Pack draft: {body.subject_name}",
        )
        await db.commit()

    return await PackAssistantService().generate_draft(body)


@packs_router.post("", response_model=SubjectPackResponse, status_code=status.HTTP_201_CREATED)
async def create_custom_pack(
    body: SaveCustomPackRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SubjectPackResponse:
    # Only admins can publish packs globally to every user's dropdown
    allow_public = body.is_public and current_user.role == UserRole.ADMIN

    record = CustomSubjectPack(
        user_id=current_user.id,
        slug=build_pack_slug(body.name),
        name=body.name.strip(),
        description=body.description.strip(),
        pedagogical_framework=body.pedagogical_framework.strip(),
        competency_standards=[c.strip() for c in body.competency_standards if c.strip()],
        slide_blueprint_rules=body.slide_blueprint_rules.strip(),
        teacher_style_guidelines=body.teacher_style_guidelines.strip(),
        preferred_layouts=list(body.preferred_layouts),
        critic_rubric=[r.strip() for r in body.critic_rubric if r.strip()],
        default_theme_name=body.default_theme_name,
        preferred_elements=body.preferred_elements,
        visual_style_prompt=body.visual_style_prompt,
        background_motif=body.background_motif,
        standards_json=body.standards.model_dump(mode="json") if body.standards else None,
        is_public=allow_public,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return _pack_to_response(custom_record_to_pack(record), current_user)


@packs_router.post(
    "/{slug}/copy", response_model=SubjectPackResponse, status_code=status.HTTP_201_CREATED
)
async def copy_pack(
    slug: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SubjectPackResponse:
    """"Tạo bản của tôi": chép gói xem được thành gói riêng để sửa."""
    pack = await find_subject_pack(db, slug, current_user.id)
    if pack is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy gói môn học."
        )

    suffix = " (bản của tôi)"
    name = pack.name[: 140 - len(suffix)] + suffix
    record = CustomSubjectPack(
        user_id=current_user.id,
        slug=build_pack_slug(pack.name),
        name=name,
        description=pack.description,
        pedagogical_framework=pack.pedagogical_framework,
        competency_standards=list(pack.competency_standards),
        slide_blueprint_rules=pack.slide_blueprint_rules,
        teacher_style_guidelines=pack.teacher_style_guidelines,
        preferred_layouts=list(pack.preferred_layouts),
        critic_rubric=list(pack.critic_rubric),
        default_theme_name=pack.default_theme.name,
        preferred_elements=list(pack.preferred_elements),
        visual_style_prompt=pack.visual_style_prompt,
        background_motif=pack.background_motif,
        standards_json=pack.standards.model_dump(mode="json"),
        is_public=False,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return _pack_to_response(custom_record_to_pack(record), current_user)


@packs_router.put("/{slug}", response_model=SubjectPackResponse)
async def update_custom_pack(
    slug: str,
    body: SaveCustomPackRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SubjectPackResponse:
    if slug in BUILTIN_SUBJECT_PACKS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Built-in system packs cannot be modified.",
        )

    result = await db.execute(select(CustomSubjectPack).where(CustomSubjectPack.slug == slug))
    record = result.scalar_one_or_none()
    if not record or (record.user_id != current_user.id and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom pack not found.")

    if current_user.role == UserRole.ADMIN and "is_public" in body.model_fields_set:
        if body.is_public:
            # Gói của giáo viên: từ đây là bản sao, nội dung gửi lên không ghi vào gói gốc.
            record = await publish_pack(db, record)
        else:
            record.is_public = False

    record.name = body.name.strip()
    record.description = body.description.strip()
    record.pedagogical_framework = body.pedagogical_framework.strip()
    record.competency_standards = [c.strip() for c in body.competency_standards if c.strip()]
    record.slide_blueprint_rules = body.slide_blueprint_rules.strip()
    record.teacher_style_guidelines = body.teacher_style_guidelines.strip()
    record.preferred_layouts = list(body.preferred_layouts)
    record.critic_rubric = [r.strip() for r in body.critic_rubric if r.strip()]
    for name in ("preferred_elements", "visual_style_prompt", "background_motif"):
        if name in body.model_fields_set:
            setattr(record, name, getattr(body, name))
    record.default_theme_name = body.default_theme_name
    if body.standards is not None:
        record.standards_json = body.standards.model_dump(mode="json")

    await db.commit()
    await db.refresh(record)
    return _pack_to_response(custom_record_to_pack(record), current_user)


@packs_router.delete("/{slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_custom_pack(
    slug: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    if slug in BUILTIN_SUBJECT_PACKS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Built-in system packs cannot be deleted.",
        )

    result = await db.execute(select(CustomSubjectPack).where(CustomSubjectPack.slug == slug))
    record = result.scalar_one_or_none()
    if not record or (record.user_id != current_user.id and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom pack not found.")

    await db.delete(record)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
