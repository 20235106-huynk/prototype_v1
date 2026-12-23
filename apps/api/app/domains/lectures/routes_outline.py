"""Bước duyệt dàn ý: đề xuất, lưu, và soạn slide từ dàn ý."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.domains.auth.deps import get_current_user
from app.domains.auth.models import User
from app.domains.lectures.access import get_owned_lecture
from app.domains.lectures.editing import invalid, lock_for_edit
from app.domains.lectures.lecture_view import to_lecture_detail
from app.domains.lectures.models import Lecture, LectureStatus, RunKind
from app.domains.lectures.pricing import cost_within_quota, free_runs_left
from app.domains.lectures.runs import start_run
from app.domains.lectures.schemas import (
    LectureDetail,
    LectureRun,
    RunAccepted,
    SaveOutlineRequest,
)
from app.domains.lectures.source import lesson_sections, outline_source_hash

router = APIRouter(prefix="/lectures", tags=["Lectures: dàn ý"])


# TODO(PR-CORE-03): Các lệnh chạy AI dùng chung giới hạn 10 lần/phút theo user_id.
@router.post(
    "/{lecture_id}/outline", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def create_outline(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """AI đề xuất dàn ý (0 credit trong hạn mức ngày, vượt ngưỡng thu COST_OVER_QUOTA_RUN)."""
    free_left = await free_runs_left(db, user_id=lecture.user_id, kind=RunKind.OUTLINE)
    job = await start_run(
        db, lecture_id=lecture.id, kind=RunKind.OUTLINE, cost=cost_within_quota(free_left)
    )
    return RunAccepted(job=LectureRun.model_validate(job))


@router.put("/{lecture_id}/outline", response_model=LectureDetail)
async def save_outline(
    body: SaveOutlineRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LectureDetail:
    """Lưu dàn ý giáo viên đã sửa hoặc tự viết."""
    lecture = await lock_for_edit(db, lecture.id, content_version=body.content_version)
    # Phần để trống số slide vẫn cần ít nhất một slide.
    total = sum(section.slide_count or 1 for section in body.sections)
    if total > settings.MAX_DECK_SLIDES:
        raise invalid(
            f"Một bài có tối đa {settings.MAX_DECK_SLIDES} slide, dàn ý đang cần ít nhất {total}."
        )
    used = {code for section in body.sections for code in section.source_section_ids}
    known = {section.section_code for section in await lesson_sections(db, lecture)}
    if wrong := sorted(used - known):
        raise invalid(f"Mục nguồn không có trong phần tài liệu của bài: {', '.join(wrong)}.")

    lecture.outline_json = [section.model_dump() for section in body.sections]
    lecture.outline_source_hash = outline_source_hash(lecture)
    if lecture.status == LectureStatus.DRAFT:
        lecture.status = LectureStatus.OUTLINE_READY
    lecture.content_version += 1
    await db.commit()
    return await to_lecture_detail(db, lecture, owner=current_user)


@router.post(
    "/{lecture_id}/slides", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def create_slides(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """Duyệt dàn ý và soạn slide (COST_SLIDE_GENERATION)."""
    job = await start_run(
        db, lecture_id=lecture.id, kind=RunKind.SLIDES, cost=settings.COST_SLIDE_GENERATION
    )
    return RunAccepted(job=LectureRun.model_validate(job))


@router.post(
    "/{lecture_id}/quick-create", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def quick_create(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """Tạo nhanh: thu luôn COST_SLIDE_GENERATION ngay từ đầu trên một lần chạy slides."""
    job = await start_run(
        db,
        lecture_id=lecture.id,
        kind=RunKind.SLIDES,
        cost=settings.COST_SLIDE_GENERATION,
        run_input={"propose_outline": True},
    )
    return RunAccepted(job=LectureRun.model_validate(job))
