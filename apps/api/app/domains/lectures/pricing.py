"""Hạn mức miễn phí mỗi ngày và chi phí dự kiến của một bài giảng.

Hạn mức tính theo tài khoản, theo ngày UTC, đếm lần thành công và lần đang chạy (spec/02, mục 4).
"""

from collections.abc import Iterable
from datetime import UTC, datetime, time
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.credits.daily_quota import used_today
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus, RunKind
from app.domains.lectures.schemas import (
    ConflictDetail,
    DailyFreeQuota,
    LectureEstimate,
    VideoUpdatePlan,
)
from app.media.slide_spec import SlideDeckSpec


def _daily_free_limit(kind: RunKind) -> int:
    if kind == RunKind.OUTLINE:
        return settings.DAILY_FREE_OUTLINE_RUNS
    if kind == RunKind.NARRATION:
        return settings.DAILY_FREE_NARRATION_RUNS
    raise ValueError(f"Lần chạy {kind.value} không có hạn mức miễn phí.")


def _start_of_day() -> datetime:
    return datetime.combine(datetime.now(UTC).date(), time.min, tzinfo=UTC)


async def free_extractions_left(db: AsyncSession, *, user_id: UUID) -> int:
    """Số lượt AI tách bảng chương trình còn miễn phí hôm nay."""
    # Bộ đếm nằm ở user, không đếm theo bảng curricula, để xóa chương trình không lấy lại được lượt.
    counter = await db.execute(
        select(User.daily_extraction_count, User.extraction_quota_date).where(User.id == user_id)
    )
    return max(0, settings.DAILY_FREE_CURRICULUM_EXTRACTIONS - used_today(*counter.one()))


async def free_runs_left(db: AsyncSession, *, user_id: UUID, kind: RunKind) -> int:
    """Số lần chạy miễn phí còn lại hôm nay. Lần chạy tính vào ngày nó được tạo.

    Để trừ tiền thì phải gọi khi đang khóa dòng user, như start_run.
    """
    limit = _daily_free_limit(kind)
    deleted_count = (
        User.deleted_outline_runs if kind == RunKind.OUTLINE else User.deleted_narration_runs
    )
    deleted = await db.execute(
        select(deleted_count, User.deleted_runs_date).where(User.id == user_id)
    )
    used = await db.scalar(
        select(func.count())
        .select_from(LectureJob)
        .where(
            LectureJob.user_id == user_id,
            LectureJob.kind == kind,
            # Tính cả lần đang chạy, để chạy nhiều bài cùng lúc không vượt được hạn mức.
            LectureJob.status.not_in([LectureJobStatus.FAILED, LectureJobStatus.CANCELLED]),
            LectureJob.created_at >= _start_of_day(),
        )
    )
    return max(0, limit - (used or 0) - used_today(*deleted.one()))


def keep_quota_of_deleted_runs(user: User, runs: Iterable[LectureJob]) -> None:
    """Chuyển lượt miễn phí đã dùng hôm nay sang bộ đếm ở user, để xóa bài không lấy lại được lượt.

    Gọi khi đang khóa dòng user, trong cùng giao dịch với việc xóa.
    """
    today = datetime.now(UTC).date()
    if user.deleted_runs_date != today:
        user.deleted_outline_runs = user.deleted_narration_runs = 0
        user.deleted_runs_date = today
    for run in runs:
        if run.status != LectureJobStatus.COMPLETED or run.created_at < _start_of_day():
            continue
        if run.kind == RunKind.OUTLINE:
            user.deleted_outline_runs += 1
        elif run.kind == RunKind.NARRATION:
            user.deleted_narration_runs += 1


def free_previews_left(owner: User | None) -> int:
    """Số lượt nghe thử miễn phí còn lại hôm nay của chủ bài."""
    if owner is None:
        return settings.DAILY_FREE_NARRATION_PREVIEWS
    used = used_today(owner.daily_preview_count, owner.preview_quota_date)
    return max(0, settings.DAILY_FREE_NARRATION_PREVIEWS - used)


def cost_within_quota(free_left: int) -> int:
    """Còn lượt miễn phí thì 0 credit, hết lượt thì COST_OVER_QUOTA_RUN."""
    return 0 if free_left > 0 else settings.COST_OVER_QUOTA_RUN


def check_expected_cost(cost: int, expected_cost: int | None) -> None:
    """Ném 409 nếu phí thật khác số giáo viên vừa đồng ý. Không gửi số nào thì không kiểm tra."""
    if expected_cost is None or expected_cost == cost:
        return
    detail = ConflictDetail(
        code="cost_changed",
        message=f"Phí vừa đổi thành {cost} credit. Bạn xem lại rồi bấm lần nữa nhé.",
    )
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail.model_dump())


def video_cost(plan: VideoUpdatePlan | None) -> int:
    """Phí dựng video: lần đầu thu COST_VIDEO_EXPORT, các lần sau thu phí cập nhật."""
    return plan.cost if plan else settings.COST_VIDEO_EXPORT


def _missing_image_slide_ids(lecture: Lecture) -> list[str]:
    """Các slide đang để khung chờ hình: có gợi ý hình nhưng chưa có hình nào."""
    if not lecture.deck_json:
        return []
    return [
        slide.slide_id
        for slide in SlideDeckSpec.model_validate(lecture.deck_json).slides
        if (slide.image_prompt or slide.image_hint) and not (slide.image_key or slide.figure)
    ]


async def estimate_costs(
    db: AsyncSession, lecture: Lecture, *, video_update: VideoUpdatePlan | None
) -> LectureEstimate:
    """Chi phí nếu bấm chạy bây giờ, tính theo hạn mức của chủ bài (kể cả khi Admin xem).

    `video_update` lấy từ plan_video_update.
    """
    outline_left = await free_runs_left(db, user_id=lecture.user_id, kind=RunKind.OUTLINE)
    narration_left = await free_runs_left(db, user_id=lecture.user_id, kind=RunKind.NARRATION)
    previews_left = free_previews_left(await db.get(User, lecture.user_id))
    return LectureEstimate(
        outline_cost=cost_within_quota(outline_left),
        slides_cost=settings.COST_SLIDE_GENERATION,
        slide_rewrite_cost=settings.COST_SLIDE_REWRITE,
        image_cost_per_slide=settings.COST_IMAGE_PER_SLIDE,
        narration_cost=cost_within_quota(narration_left),
        preview_cost=cost_within_quota(previews_left),
        daily_free_remaining=DailyFreeQuota(
            curriculum_extractions=await free_extractions_left(db, user_id=lecture.user_id),
            outline_runs=outline_left,
            narration_runs=narration_left,
            narration_previews=previews_left,
        ),
        missing_image_slide_ids=_missing_image_slide_ids(lecture),
        video_cost=video_cost(video_update),
        video_update=video_update,
        max_deck_slides=settings.MAX_DECK_SLIDES,
        image_generation_enabled=settings.IMAGE_GEN_ENABLED,
    )
