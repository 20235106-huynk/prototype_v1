"""Bài giảng: tạo, xem, sửa thông tin, xóa, nhân bản, theo dõi và dừng lần chạy."""

import json
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only, selectinload

from app.core.config import settings
from app.core.database import AsyncSessionLocal, get_db
from app.core.redis import lecture_subscription
from app.domains.auth.deps import get_current_user, get_current_user_sse
from app.domains.auth.models import User
from app.domains.cleanup import FileOwner, remove_files_twice
from app.domains.credits.models import CreditTransaction, CreditTransactionType
from app.domains.curricula.models import CurriculumStatus
from app.domains.lectures import deletion
from app.domains.lectures.access import (
    get_owned_lecture,
    get_viewable_lecture,
    get_viewable_lecture_sse,
)
from app.domains.lectures.curriculum_fill import (
    find_visible_item,
    get_usable_item,
    lesson_fields,
    suggested_pages,
)
from app.domains.lectures.duplicate import create_copy
from app.domains.lectures.editing import (
    check_page_range,
    get_own_material,
    invalid,
    lock_for_edit,
    require_pack,
)
from app.domains.lectures.lecture_view import to_lecture_detail, to_lecture_summary
from app.domains.lectures.models import Lecture, LectureJob
from app.domains.lectures.pack_choices import (
    apply_choice_changes,
    manifest_of,
    validate_new_choices,
)
from app.domains.lectures.pricing import estimate_costs
from app.domains.lectures.runs import FINISHED_STATUSES, cancel_run
from app.domains.lectures.schemas import (
    CancelledRun,
    CreateLectureRequest,
    LectureDetail,
    LectureEstimate,
    LectureRun,
    LectureSummary,
    RenderOptions,
    UpdateLectureRequest,
)
from app.domains.lectures.video_update import plan_video_update
from app.domains.materials.models import LearningMaterial

router = APIRouter(prefix="/lectures", tags=["Lectures"])

# Phải giống UNTITLED ở apps/web/src/features/create-lecture/draft-form.ts.
DEFAULT_TITLE = "Bài giảng chưa đặt tên"
# Chỉ các trường này được gửi null để xóa giá trị.
NULLABLE_FIELDS = {"material_id", "curriculum_item_id", "source_page_start", "source_page_end"}
# Sự kiện SSE báo lần chạy đã kết thúc.
END_EVENTS = {"completed", "failed", "cancelled"}
# Sự kiện của lần chạy khác có thể tới dồn dập: chỉ hỏi DB tối đa một lần mỗi khoảng này.
FINISH_CHECK_SEC = 5.0
# Số bài tối đa trả về trong danh sách bài giảng.
LIST_LECTURES_LIMIT = 500


@router.post("", response_model=LectureDetail, status_code=status.HTTP_201_CREATED)
async def create_lecture(
    body: CreateLectureRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Tạo bài nháp: không chạy AI, không trừ credit."""
    material = None
    if body.material_id is not None:
        material = await get_own_material(db, body.material_id, current_user.id)
    if body.curriculum_item_id is not None:
        body = await _filled_from_curriculum(db, body, material, current_user.id)
    await require_pack(db, body.subject_pack, current_user.id)
    lesson_type_id, activity_minutes, pack_options = validate_new_choices(
        manifest_of(body.subject_pack),
        lesson_type_id=body.lesson_type_id,
        activity_minutes=body.activity_minutes,
        pack_options=body.pack_options,
        duration_minutes=body.duration_minutes,
    )
    check_page_range(material, body.source_page_start, body.source_page_end)

    options = body.render_options
    _check_slide_count(options)
    title = (body.title or "").strip()
    if not title and material:
        title = Path(material.filename).stem.strip()[:200]

    lecture = Lecture(
        **body.model_dump(
            exclude={
                "title",
                "render_options",
                "lesson_type_id",
                "activity_minutes",
                "pack_options",
            }
        ),
        lesson_type_id=lesson_type_id,
        activity_minutes=activity_minutes,
        pack_options=pack_options,
        title=title or DEFAULT_TITLE,
        render_options=options.model_dump(mode="json"),
        user_id=current_user.id,
        jobs=[],
    )
    db.add(lecture)
    await db.commit()
    return await to_lecture_detail(db, lecture, owner=current_user)


async def _filled_from_curriculum(
    db: AsyncSession,
    body: CreateLectureRequest,
    material: LearningMaterial | None,
    user_id: UUID,
) -> CreateLectureRequest:
    """Chép thông tin từ chương trình vào những trường người gọi không gửi."""
    item, curriculum = await get_usable_item(db, body.curriculum_item_id, user_id)
    sent = body.model_fields_set
    # Tên để trống thì không giữ được, nên vẫn lấy tên trong chương trình.
    if not (body.title or "").strip():
        sent = sent - {"title"}
    fields = {k: v for k, v in lesson_fields(item, curriculum).items() if k not in sent}
    if not sent & {"source_page_start", "source_page_end"}:
        fields |= suggested_pages(item, material)
    return body.model_copy(update=fields)


@router.get("", response_model=list[LectureSummary])
async def list_lectures(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[LectureSummary]:
    result = await db.execute(
        select(Lecture)
        .options(
            load_only(
                Lecture.id,
                Lecture.material_id,
                Lecture.title,
                Lecture.grade_level,
                Lecture.duration_minutes,
                Lecture.subject_pack,
                Lecture.language,
                Lecture.status,
                Lecture.created_at,
                Lecture.updated_at,
                raiseload=True,
            ),
            selectinload(Lecture.jobs).load_only(
                LectureJob.id,
                LectureJob.lecture_id,
                LectureJob.kind,
                LectureJob.status,
                LectureJob.progress,
                LectureJob.credit_cost,
                LectureJob.target_slide_ids,
                LectureJob.agent_trace,
                LectureJob.video_key,
                LectureJob.error_message,
                LectureJob.created_at,
                LectureJob.updated_at,
                raiseload=True,
            ),
        )
        .where(Lecture.user_id == current_user.id)
        .order_by(Lecture.created_at.desc())
        .limit(LIST_LECTURES_LIMIT)
    )
    return [to_lecture_summary(lecture) for lecture in result.scalars().all()]


@router.get("/{lecture_id}", response_model=LectureDetail)
async def get_lecture(
    lecture: Lecture = Depends(get_viewable_lecture),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    owner = current_user if lecture.user_id == current_user.id else None
    return await to_lecture_detail(db, lecture, owner=owner)


@router.patch("/{lecture_id}", response_model=LectureDetail)
async def update_lecture(
    body: UpdateLectureRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Sửa thông tin tiết dạy. Chỉ đổi trường được gửi."""
    changes = body.model_dump(exclude_unset=True, exclude={"content_version", "render_options"})
    nulls = [name for name, value in changes.items() if value is None]
    if "render_options" in body.model_fields_set and body.render_options is None:
        nulls.append("render_options")
    if wrong := sorted(set(nulls) - NULLABLE_FIELDS):
        raise invalid(f"Không được để trống: {', '.join(wrong)}.")
    if "title" in changes:
        changes["title"] = changes["title"].strip()
        if not changes["title"]:
            raise invalid("Tên bài không được để trống.")

    lecture = await lock_for_edit(db, lecture.id, content_version=body.content_version)
    await _apply_curriculum(db, lecture, changes)
    if "subject_pack" in changes:
        await require_pack(db, changes["subject_pack"], lecture.user_id)
    target_pack = changes.get("subject_pack", lecture.subject_pack)
    apply_choice_changes(lecture, changes, manifest_of(target_pack))
    options = _updated_options(lecture, body.render_options)

    for name, value in changes.items():
        setattr(lecture, name, value)
    lecture.render_options = options.model_dump(mode="json")
    lecture.content_version += 1
    await db.commit()
    return await to_lecture_detail(db, lecture, owner=current_user)


async def _apply_curriculum(db: AsyncSession, lecture: Lecture, changes: dict[str, Any]) -> None:
    """Kiểm tra nguồn và điền phần còn thiếu từ chương trình dạy vào `changes`."""
    sent = set(changes)
    item_id = changes.get("curriculum_item_id", lecture.curriculum_item_id)
    # Gửi lại đúng bài đang gắn thì không kiểm tra: chương trình có thể đã bị chuyển riêng tư.
    linking = item_id is not None and item_id != lecture.curriculum_item_id
    item = None
    if linking:
        item, curriculum = await get_usable_item(db, item_id, lecture.user_id)
        fields = lesson_fields(item, curriculum)
        # Đổi sang bài khác thì không giữ yêu cầu cần đạt của bài cũ.
        if lecture.curriculum_item_id is not None:
            fields.setdefault("objectives", [])
        changes.update({k: v for k, v in fields.items() if k not in sent})

    await _check_source(db, lecture, changes)

    material_id = changes.get("material_id", lecture.material_id)
    attached = material_id != lecture.material_id
    if material_id is None or sent & {"source_page_start", "source_page_end"}:
        return
    if not linking and attached and item_id is not None:
        found = await find_visible_item(db, item_id, lecture.user_id)
        if found and found[1].status == CurriculumStatus.READY:
            item = found[0]
    if item and (linking or attached):
        changes.update(suggested_pages(item, await db.get(LearningMaterial, material_id)))


async def _check_source(db: AsyncSession, lecture: Lecture, changes: dict[str, Any]) -> None:
    """Kiểm tra học liệu và khoảng trang sau khi gộp phần sửa. Có thể thêm vào `changes`."""
    material_id = changes.get("material_id", lecture.material_id)
    if material_id != lecture.material_id:
        # Khoảng trang cũ là của tài liệu cũ.
        changes.setdefault("source_page_start", None)
        changes.setdefault("source_page_end", None)
    # Không đụng tới nguồn thì không kiểm tra, để vẫn sửa được bài có tài liệu đã bị xóa.
    if not changes.keys() & {"material_id", "source_page_start", "source_page_end"}:
        return
    material = None
    if material_id is not None:
        material = await get_own_material(db, material_id, lecture.user_id)
    check_page_range(
        material,
        changes.get("source_page_start", lecture.source_page_start),
        changes.get("source_page_end", lecture.source_page_end),
    )


def _check_slide_count(options: RenderOptions) -> None:
    if (options.slide.target_slide_count or 0) > settings.MAX_DECK_SLIDES:
        raise invalid(f"Một bài có tối đa {settings.MAX_DECK_SLIDES} slide.")


def _updated_options(lecture: Lecture, sent: RenderOptions | None) -> RenderOptions:
    """Không gửi số slide thì giữ số đang lưu; gửi null là để AI soạn tới khi đủ nội dung."""
    old = RenderOptions.model_validate(lecture.render_options or {})
    if sent is None:
        return old
    if "target_slide_count" not in sent.slide.model_fields_set:
        sent.slide.target_slide_count = old.slide.target_slide_count
    else:
        _check_slide_count(sent)
    return sent


@router.get("/{lecture_id}/estimate", response_model=LectureEstimate)
async def estimate_lecture(
    voice: str | None = Query(default=None, max_length=64),
    speech_rate: float | None = Query(default=None, ge=0.75, le=1.35),
    lecture: Lecture = Depends(get_viewable_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureEstimate:
    """Chi phí dự kiến. Web hỏi ở đây, không tự tính.

    Phí cập nhật video tùy vào giọng và tốc độ; không gửi thì tính theo lựa chọn đang lưu.
    """
    video = RenderOptions.model_validate(lecture.render_options or {}).video
    video.voice = voice or video.voice
    video.speech_rate = speech_rate or video.speech_rate
    plan = await plan_video_update(db, lecture, video)
    return await estimate_costs(db, lecture, video_update=plan)


@router.delete("/{lecture_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lecture(
    background: BackgroundTasks,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Xóa bài và file của bài. Sổ cái credit giữ nguyên."""
    lecture_id, user_id = lecture.id, lecture.user_id
    await deletion.delete_lecture(db, lecture_id=lecture_id, user_id=user_id)
    background.add_task(remove_files_twice, FileOwner.LECTURE, lecture_id, user_id)


@router.post(
    "/{lecture_id}/duplicate", response_model=LectureDetail, status_code=status.HTTP_201_CREATED
)
async def duplicate_lecture(
    lecture: Lecture = Depends(get_owned_lecture),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Nhân bản thành bài mới, không tốn credit."""
    copy = await create_copy(db, lecture)
    return await to_lecture_detail(db, copy, owner=current_user)


@router.post("/{lecture_id}/runs/{job_id}/cancel", response_model=CancelledRun)
async def cancel_lecture_run(
    job_id: UUID,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> CancelledRun:
    """Dừng một lần chạy đang hoạt động."""
    job = await cancel_run(db, lecture_id=lecture.id, job_id=job_id)
    # Đọc từ sổ cái, để bấm Dừng lần hai vẫn báo đúng số đã hoàn.
    refunded = await db.scalar(
        select(func.coalesce(func.sum(CreditTransaction.amount), 0)).where(
            CreditTransaction.lecture_job_id == job.id,
            CreditTransaction.tx_type == CreditTransactionType.JOB_REFUND,
        )
    )
    return CancelledRun(**LectureRun.model_validate(job).model_dump(), refunded_credits=refunded)


@router.get("/{lecture_id}/stream")
async def stream_lecture(
    lecture: Lecture = Depends(get_viewable_lecture_sse),
    current_user: User = Depends(get_current_user_sse),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Luồng SSE: snapshot, rồi sự kiện của lần chạy đang hoạt động."""
    lecture_id, viewer_id = lecture.id, current_user.id
    # Luồng có thể mở rất lâu, không được giữ kết nối DB.
    await db.close()
    return StreamingResponse(
        _lecture_events(lecture_id, viewer_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _snapshot(lecture_id: UUID, viewer_id: UUID) -> LectureDetail | None:
    async with AsyncSessionLocal() as db:
        lecture = await db.get(Lecture, lecture_id, options=[selectinload(Lecture.jobs)])
        if lecture is None:
            return None
        owner = await db.get(User, viewer_id) if viewer_id == lecture.user_id else None
        return await to_lecture_detail(db, lecture, owner=owner)


async def _run_finished(job_id: UUID) -> bool:
    async with AsyncSessionLocal() as db:
        job_status = await db.scalar(select(LectureJob.status).where(LectureJob.id == job_id))
    return job_status is None or job_status in FINISHED_STATUSES


async def _lecture_events(lecture_id: UUID, viewer_id: UUID) -> AsyncIterator[str]:
    # Đăng ký kênh trước khi đọc DB, để không lọt sự kiện phát ra giữa hai bước.
    async with lecture_subscription(str(lecture_id)) as events:
        detail = await _snapshot(lecture_id, viewer_id)
        if detail is None:
            return
        yield _sse("snapshot", detail.model_dump(mode="json"))
        if detail.active_run is None:
            return
        run_id = detail.active_run.id
        checked_at = time.monotonic()
        async for event in events:
            if event is not None and event["data"].get("job_id") == str(run_id):
                yield _sse(event["event"], event["data"])
                if event["event"] in END_EVENTS:
                    return
                continue
            # Lần chạy trước (vừa bị dừng) có thể còn phát sự kiện vào cùng kênh: không gửi đi,
            # chỉ nhân dịp đó kiểm tra DB như lúc im lặng.
            if event is not None and time.monotonic() - checked_at < FINISH_CHECK_SEC:
                continue
            checked_at = time.monotonic()
            if await _run_finished(run_id):
                # Sự kiện kết thúc đã lỡ vì Redis lỗi: không đóng thì luồng mở mãi.
                if detail := await _snapshot(lecture_id, viewer_id):
                    yield _sse("snapshot", detail.model_dump(mode="json"))
                return
            if event is None:
                yield ": ping\n\n"
