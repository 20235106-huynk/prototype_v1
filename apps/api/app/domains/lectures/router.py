import json
from collections.abc import AsyncGenerator
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.redis import get_arq_pool, subscribe_lecture_events
from app.core.storage import get_storage
from app.domains.auth.deps import get_current_user, get_current_user_sse, get_optional_user
from app.domains.auth.models import User, UserRole
from app.domains.credits.models import CreditTransactionType
from app.domains.credits.service import CreditService
from app.domains.lectures.models import CustomSubjectPack, LectureJob, LectureJobStatus
from app.domains.lectures.pack_assistant import PackAssistantService
from app.domains.lectures.packs import (
    BUILTIN_SUBJECT_PACKS,
    SubjectPack,
    build_pack_slug,
    custom_record_to_pack,
    list_available_packs,
    resolve_subject_pack,
)
from app.domains.lectures.schemas import (
    CreateLectureRequest,
    GeneratePackDraftRequest,
    LectureJobResponse,
    SaveCustomPackRequest,
    SubjectPackDraft,
    SubjectPackResponse,
    UpdateDeckAndRerenderRequest,
)
from app.domains.materials.models import LearningMaterial

packs_router = APIRouter(prefix="/packs", tags=["Subject Packs"])
lectures_router = APIRouter(prefix="/lectures", tags=["Lectures"])


def _pack_to_response(pack: SubjectPack, current_user: User | None) -> SubjectPackResponse:
    is_owned = bool(
        current_user is not None
        and pack.source == "custom"
        and (pack.owner_id == current_user.id or current_user.role == UserRole.ADMIN)
    )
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


# TODO(PR-CORE-03): Gắn rate_limit 8 lần/phút theo user_id.
@packs_router.post("/generate-draft", response_model=SubjectPackDraft)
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


# TODO(PR-FLOW-13): Cho tạo gói riêng từ gói có sẵn ("Tạo bản của tôi") và lưu được standards_json.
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
        is_public=allow_public,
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

    record.name = body.name.strip()
    record.description = body.description.strip()
    record.pedagogical_framework = body.pedagogical_framework.strip()
    record.competency_standards = [c.strip() for c in body.competency_standards if c.strip()]
    record.slide_blueprint_rules = body.slide_blueprint_rules.strip()
    record.teacher_style_guidelines = body.teacher_style_guidelines.strip()
    record.preferred_layouts = list(body.preferred_layouts)
    record.critic_rubric = [r.strip() for r in body.critic_rubric if r.strip()]
    record.default_theme_name = body.default_theme_name
    if current_user.role == UserRole.ADMIN:
        record.is_public = body.is_public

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


# TODO(PR-FLOW-01): Trả dữ liệu từ bảng lectures, kèm lần chạy đang hoạt động hoặc lần lỗi gần nhất.
def _to_response(job: LectureJob) -> LectureJobResponse:
    storage = get_storage()
    return LectureJobResponse(
        id=job.id,
        material_id=job.material_id,
        title=job.title,
        subject_pack=job.subject_pack,
        output_mode=job.output_mode,
        include_images=job.include_images,
        language=job.language,
        voice=job.voice,
        status=job.status,
        progress=job.progress,
        credit_cost=job.credit_cost,
        lesson_plan_md=job.lesson_plan_md,
        deck_json=job.deck_json,
        render_options=job.render_options,
        agent_trace=job.agent_trace,
        slide_html_url=storage.get_public_url(job.slide_html_key) if job.slide_html_key else None,
        slide_image_urls=[storage.get_public_url(k) for k in (job.slide_image_keys or [])],
        # TODO(PR-FLOW-07): Trả thêm cờ video_outdated (so input_hash với nội dung hiện tại).
        # TODO(PR-FLOW-08): Video nằm ở bucket riêng tư: trả URL có hạn, không trả URL công khai.
        video_url=storage.get_public_url(job.video_key) if job.video_key else None,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


# TODO(PR-FLOW-03): Chỉ tạo bài nháp (201): không trừ credit, không chạy AI. Thêm PATCH /{id},
# POST /{id}/outline (giới hạn số lần) và PUT /{id}/outline (kiểm content_version, mã sec_XX).
# TODO(PR-FLOW-02): Thêm GET /{id}/estimate để web hỏi phí, không tự tính.
# TODO(PR-FLOW-04): Thêm POST /{id}/slides và POST /{id}/quick-create (outline rồi slides).
# TODO(PR-CORE-03): Các lệnh chạy AI dùng chung giới hạn 10 lần/phút theo user_id.
@lectures_router.post("", response_model=LectureJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_lecture_job(
    body: CreateLectureRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureJobResponse:
    material = await db.get(LearningMaterial, body.material_id)
    if not material or (material.user_id != current_user.id and current_user.role != UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learning material not found.",
        )

    pack = await resolve_subject_pack(db, body.subject_pack, user_id=current_user.id)
    title = (body.title or Path(material.filename).stem).strip()[:255]
    # TODO(PR-FLOW-02): Bỏ đoạn tự tạo job và trừ tiền này, gọi start_run trong runs.py.
    cost = CreditService.estimate_job_cost(
        body.output_mode,
        body.include_images,
        target_slide_count=body.render_options.slide.target_slide_count,
    )

    job = LectureJob(
        user_id=current_user.id,
        # TODO(PR-FLOW-12): Nếu có curriculum_item_id thì chép tên bài, lớp, objectives sang bài
        # giảng.
        material_id=material.id,
        title=title,
        subject_pack=pack.id,
        output_mode=body.output_mode,
        include_images=body.include_images,
        language=body.language,
        voice=body.voice,
        status=LectureJobStatus.QUEUED,
        progress=0,
        credit_cost=cost,
        render_options=body.render_options.model_dump(mode="json"),
    )
    db.add(job)
    await db.flush()

    await CreditService.charge_for_job(
        db,
        user_id=current_user.id,
        lecture_job_id=job.id,
        cost=cost,
        description=f"Generate {body.output_mode.value} lecture: {title}",
    )
    await db.commit()
    await db.refresh(job)

    arq_pool = await get_arq_pool()
    await arq_pool.enqueue_job("process_lecture_job", str(job.id))

    return _to_response(job)


# TODO(PR-FLOW-09): Thêm POST /{id}/duplicate: chép thông tin, dàn ý, slide và file hình; không chép
# video, lần chạy, link chia sẻ. Chỉ chủ bài được nhân bản.
# TODO(PR-FLOW-06): Thêm POST /{id}/narration và /{id}/narration/preview (giới hạn số lần).
# TODO(PR-FLOW-07): Thêm POST /{id}/videos: chụp slide vào deck_snapshot; lời đọc thiếu hoặc cũ thì
# trả 409 kèm danh sách slide_id.
@lectures_router.get("", response_model=list[LectureJobResponse])
async def list_lecture_jobs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[LectureJobResponse]:
    result = await db.execute(
        select(LectureJob)
        .where(LectureJob.user_id == current_user.id)
        .order_by(LectureJob.created_at.desc())
        .limit(50)
    )
    return [_to_response(job) for job in result.scalars().all()]


# TODO(PR-FLOW-08): Thêm PUT/DELETE /{id}/share, GET /{id}/video.mp4 và GET /share/{token} (không
# đăng nhập, chỉ trả tên bài và URL có hạn, giới hạn tần suất theo IP).
# TODO(PR-FLOW-11): Thêm POST /{id}/runs/{job_id}/cancel, gọi cancel_run trong runs.py.
# TODO(PR-PIPE-07): Thêm GET /{id}/export.pptx, kiểm tra quyền sở hữu, trả file đính kèm.
# TODO(PR-PIPE-08): Thêm POST /{id}/images (lần chạy image, 2 credit/hình) và PUT
# /{id}/slides/{slide_id}/image (tải file hoặc ID hình, không nhận URL).
# TODO(PR-PIPE-09): Thêm DELETE /{id}: đang có lần chạy thì 409, xóa xong dọn file trên storage.
# TODO(PR-LIB-05): Cho gắn visual_element_id có sẵn vào slide, 0 credit.
@lectures_router.get("/{job_id}", response_model=LectureJobResponse)
async def get_lecture_job(
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureJobResponse:
    job = await db.get(LectureJob, job_id)
    if not job or (job.user_id != current_user.id and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture job not found.")
    return _to_response(job)


# TODO(PR-FLOW-05): Chỉ lưu, trả 200, tăng content_version; AI đang ghi hoặc bản cũ thì 409.
# Thêm POST /{id}/slides/{slide_id}/rewrite và POST /{id}/deck/restore.
@lectures_router.patch("/{job_id}/deck", response_model=LectureJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def update_deck_and_rerender(
    job_id: UUID,
    body: UpdateDeckAndRerenderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureJobResponse:
    job = await db.get(LectureJob, job_id)
    if not job or (job.user_id != current_user.id and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture job not found.")

    # TODO(PR-FLOW-02): Bỏ phí nâng cấp; lưu slide không trừ credit.
    if body.output_mode is not None and body.output_mode != job.output_mode:
        upgrade_delta = CreditService.estimate_upgrade_delta(job.output_mode, body.output_mode)
        if upgrade_delta > 0:
            await CreditService.charge_for_job(
                db,
                user_id=job.user_id,
                lecture_job_id=job.id,
                cost=upgrade_delta,
                description=f"Upgrade lecture to video: {job.title}",
            )
            job.credit_cost += upgrade_delta
        job.output_mode = body.output_mode

    # TODO(PR-FLOW-05): Máy chủ tự giữ media theo ID. Slide đổi nội dung thì teacher_edited = true,
    # không đổi grounding_status; chỉ nút "Tôi đã kiểm tra" đặt teacher_reviewed.
    job.deck_json = body.deck.model_dump(mode="json")
    if body.voice is not None:
        job.voice = body.voice
    if body.render_options is not None:
        job.render_options = body.render_options.model_dump(mode="json")

    job.status = LectureJobStatus.RENDERING_SLIDES
    job.progress = 60
    job.error_message = None
    await db.commit()
    await db.refresh(job)

    arq_pool = await get_arq_pool()
    # TODO(PR-FLOW-07): Bỏ việc xuất lại khi lưu (rerender_lecture_job bị xóa).
    await arq_pool.enqueue_job("rerender_lecture_job", str(job.id))
    return _to_response(job)


# TODO(PR-FLOW-03): SSE theo bài giảng: đăng ký kênh Redis trước, rồi mới đọc DB gửi snapshot.
# Không giữ phiên DB trong lúc phát.
@lectures_router.get("/{job_id}/stream")
async def stream_lecture_job(
    job_id: UUID,
    current_user: User = Depends(get_current_user_sse),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    job = await db.get(LectureJob, job_id)
    if not job or (job.user_id != current_user.id and current_user.role != UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture job not found.")

    async def event_generator() -> AsyncGenerator[str, None]:
        snapshot = _to_response(job).model_dump(mode="json")
        yield f"event: snapshot\ndata: {json.dumps(snapshot, ensure_ascii=False)}\n\n"

        # TODO(PR-FLOW-11): Lần chạy đã cancelled cũng phải kết thúc luồng.
        if job.status in {LectureJobStatus.COMPLETED, LectureJobStatus.FAILED}:
            return

        async for msg in subscribe_lecture_events(str(job_id)):
            event_name = msg.get("event", "message")
            data = json.dumps(msg.get("data", {}), ensure_ascii=False)
            yield f"event: {event_name}\ndata: {data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
