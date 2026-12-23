"""Bài giảng: tạo, xem, sửa thông tin, xóa, nhân bản, theo dõi và dừng lần chạy."""

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import AsyncSessionLocal, get_db
from app.core.not_implemented import not_implemented
from app.core.redis import lecture_subscription
from app.domains.auth.deps import get_current_user, get_current_user_sse
from app.domains.auth.models import User
from app.domains.lectures.access import (
    get_owned_lecture,
    get_viewable_lecture,
    get_viewable_lecture_sse,
)
from app.domains.lectures.editing import (
    check_page_range,
    get_own_material,
    invalid,
    lock_for_edit,
    require_pack,
)
from app.domains.lectures.lecture_view import to_lecture_detail, to_lecture_summary
from app.domains.lectures.models import Lecture
from app.domains.lectures.outline_rules import lesson_structure_of, suggest_slide_count
from app.domains.lectures.packs import resolve_subject_pack
from app.domains.lectures.pricing import estimate_costs
from app.domains.lectures.schemas import (
    CreateLectureRequest,
    LectureDetail,
    LectureEstimate,
    LectureRun,
    LectureSummary,
    RenderOptions,
    UpdateLectureRequest,
)

router = APIRouter(prefix="/lectures", tags=["Lectures"])

DEFAULT_TITLE = "Bài giảng chưa đặt tên"
# Chỉ các trường này được gửi null để xóa giá trị.
NULLABLE_FIELDS = {"material_id", "curriculum_item_id", "source_page_start", "source_page_end"}


@router.post("", response_model=LectureDetail, status_code=status.HTTP_201_CREATED)
async def create_lecture(
    body: CreateLectureRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Tạo bài nháp: không chạy AI, không trừ credit."""
    # TODO(PR-FLOW-12): Có curriculum_item_id thì chép tên bài, lớp, objectives sang bài giảng.
    if body.curriculum_item_id is not None:
        not_implemented("PR-FLOW-12", "tạo bài từ chương trình dạy")

    material = None
    if body.material_id is not None:
        material = await get_own_material(db, body.material_id, current_user.id)
    pack = await require_pack(db, body.subject_pack, current_user.id)
    check_page_range(material, body.source_page_start, body.source_page_end)

    options = body.render_options
    if "target_slide_count" not in options.slide.model_fields_set:
        options.slide.target_slide_count = suggest_slide_count(
            body.duration_minutes, lesson_structure_of(pack)
        )
    title = (body.title or "").strip()
    if not title and material:
        title = Path(material.filename).stem.strip()[:200]

    lecture = Lecture(
        **body.model_dump(exclude={"title", "render_options"}),
        title=title or DEFAULT_TITLE,
        render_options=options.model_dump(mode="json"),
        user_id=current_user.id,
        jobs=[],
    )
    db.add(lecture)
    await db.commit()
    return await to_lecture_detail(db, lecture, owner=current_user)


@router.get("", response_model=list[LectureSummary])
async def list_lectures(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[LectureSummary]:
    result = await db.execute(
        select(Lecture)
        .options(selectinload(Lecture.jobs))
        .where(Lecture.user_id == current_user.id)
        .order_by(Lecture.created_at.desc())
        .limit(50)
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
    if changes.get("curriculum_item_id") is not None:
        not_implemented("PR-FLOW-12", "gắn chương trình dạy")
    if "title" in changes:
        changes["title"] = changes["title"].strip()
        if not changes["title"]:
            raise invalid("Tên bài không được để trống.")

    lecture = await lock_for_edit(db, lecture.id, content_version=body.content_version)
    await _check_source(db, lecture, changes)
    if "subject_pack" in changes:
        await require_pack(db, changes["subject_pack"], lecture.user_id)
    options = await _updated_options(db, lecture, changes, body.render_options)

    for name, value in changes.items():
        setattr(lecture, name, value)
    lecture.render_options = options.model_dump(mode="json")
    lecture.content_version += 1
    await db.commit()
    return await to_lecture_detail(db, lecture, owner=current_user)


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


async def _suggested_slides(
    db: AsyncSession, lecture: Lecture, duration: int, pack_id: str
) -> int:
    pack = await resolve_subject_pack(db, pack_id, user_id=lecture.user_id)
    return suggest_slide_count(duration, lesson_structure_of(pack))


async def _updated_options(
    db: AsyncSession, lecture: Lecture, changes: dict[str, Any], sent: RenderOptions | None
) -> RenderOptions:
    """Số slide đang bằng gợi ý cũ thì đi theo gợi ý mới; giáo viên đã chỉnh thì giữ."""
    old = RenderOptions.model_validate(lecture.render_options or {})
    old_count = old.slide.target_slide_count
    options = sent or old.model_copy(deep=True)
    # Web gửi lại cả render_options nên số trùng số đang lưu không tính là số mới.
    if (
        sent
        and "target_slide_count" in sent.slide.model_fields_set
        and sent.slide.target_slide_count != old_count
    ):
        return options

    options.slide.target_slide_count = old_count
    duration = changes.get("duration_minutes", lecture.duration_minutes)
    pack_id = changes.get("subject_pack", lecture.subject_pack)
    if (duration, pack_id) != (lecture.duration_minutes, lecture.subject_pack):
        if old_count == await _suggested_slides(
            db, lecture, lecture.duration_minutes, lecture.subject_pack
        ):
            options.slide.target_slide_count = await _suggested_slides(
                db, lecture, duration, pack_id
            )
    return options


@router.get("/{lecture_id}/estimate", response_model=LectureEstimate)
async def estimate_lecture(
    lecture: Lecture = Depends(get_viewable_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureEstimate:
    """Chi phí dự kiến. Web hỏi ở đây, không tự tính."""
    return await estimate_costs(db, lecture)


@router.delete("/{lecture_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lecture(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Xóa bài và file của bài. Sổ cái credit giữ nguyên."""
    # TODO(PR-PIPE-09): Đang có lần chạy thì 409; xóa xong thì dọn file trên storage.
    not_implemented("PR-PIPE-09", "xóa bài giảng")


@router.post(
    "/{lecture_id}/duplicate", response_model=LectureDetail, status_code=status.HTTP_201_CREATED
)
async def duplicate_lecture(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Nhân bản thành bài mới, không tốn credit."""
    # TODO(PR-FLOW-09): Chép thông tin, dàn ý, slide và file hình; không chép video, lần chạy,
    # link chia sẻ. Đặt source_lecture_id.
    not_implemented("PR-FLOW-09", "nhân bản bài giảng")


@router.post("/{lecture_id}/runs/{job_id}/cancel", response_model=LectureRun)
async def cancel_lecture_run(
    job_id: UUID,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> LectureRun:
    """Dừng một lần chạy đang hoạt động."""
    # TODO(PR-FLOW-11): Gọi cancel_run trong runs.py.
    not_implemented("PR-FLOW-11", "dừng lần chạy")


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


async def _lecture_events(lecture_id: UUID, viewer_id: UUID) -> AsyncIterator[str]:
    # Đăng ký kênh trước khi đọc DB, để không lọt sự kiện phát ra giữa hai bước.
    async with lecture_subscription(str(lecture_id)) as events:
        detail = await _snapshot(lecture_id, viewer_id)
        if detail is None:
            return
        yield _sse("snapshot", detail.model_dump(mode="json"))
        if detail.active_run is None:
            return
        async for event in events:
            yield ": ping\n\n" if event is None else _sse(event["event"], event["data"])
