"""Đổi bản ghi Lecture (đã nạp kèm jobs) thành dữ liệu trả về cho web."""

from datetime import UTC, datetime

from app.core.config import settings
from app.core.storage import get_storage
from app.domains.auth.models import User
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus, RunKind
from app.domains.lectures.runs import FINISHED_STATUSES
from app.domains.lectures.schemas import (
    LectureDetail,
    LectureRun,
    LectureSummary,
    LectureVideo,
)
from app.media.slide_spec import SlideDeckSpec
from app.media.slide_urls import fill_media_urls


def _latest_video_run(lecture: Lecture) -> LectureJob | None:
    videos = [
        job
        for job in lecture.jobs
        if job.kind == RunKind.VIDEO
        and job.status == LectureJobStatus.COMPLETED
        and job.video_key
    ]
    return max(videos, key=lambda job: job.created_at, default=None)


def _daily_narration_previews_left(owner: User | None) -> int:
    """Số lượt nghe thử miễn phí còn lại hôm nay (UTC) của chủ bài."""
    if owner is None:
        return settings.DAILY_FREE_NARRATION_PREVIEWS
    today = datetime.now(UTC).date()
    used = owner.daily_preview_count if owner.preview_quota_date == today else 0
    return max(0, settings.DAILY_FREE_NARRATION_PREVIEWS - used)


def to_lecture_summary(lecture: Lecture) -> LectureSummary:
    """Một dòng trong danh sách: kèm lần chạy đang hoạt động, hoặc lần vừa lỗi."""
    active = next((job for job in lecture.jobs if job.status not in FINISHED_STATUSES), None)
    newest = max(lecture.jobs, key=lambda job: job.created_at, default=None)
    failed = newest if newest and newest.status == LectureJobStatus.FAILED else None
    return LectureSummary(
        id=lecture.id,
        material_id=lecture.material_id,
        title=lecture.title,
        grade_level=lecture.grade_level,
        duration_minutes=lecture.duration_minutes,
        subject_pack=lecture.subject_pack,
        language=lecture.language,
        status=lecture.status,
        has_video=_latest_video_run(lecture) is not None,
        active_run=LectureRun.model_validate(active) if active else None,
        last_failed_run=LectureRun.model_validate(failed) if failed else None,
        created_at=lecture.created_at,
        updated_at=lecture.updated_at,
    )


def to_lecture_detail(lecture: Lecture, owner: User | None = None) -> LectureDetail:
    """Toàn bộ một bài giảng. Truyền `owner` để tính lượt nghe thử mà không lazy-load quan hệ."""
    deck = SlideDeckSpec.model_validate(lecture.deck_json) if lecture.deck_json else None
    if deck:
        fill_media_urls(deck)

    video_run = _latest_video_run(lecture)
    latest_video = None
    if video_run:
        # TODO(PR-FLOW-08): Video nằm ở bucket riêng tư: trả URL có hạn, không trả URL công khai.
        latest_video = LectureVideo(
            job_id=video_run.id,
            video_url=get_storage().get_public_url(video_run.video_key),
            created_at=video_run.created_at,
        )

    # TODO(PR-FLOW-03): Tính outline_outdated (so outline_source_hash với thông tin nguồn/tiết).
    # TODO(PR-FLOW-04): Tính slides_outdated (so slides_source_hash với outline_json hiện tại).
    # TODO(PR-FLOW-07): Tính video_outdated (so input_hash với nội dung hiện tại).
    # TODO(PR-FLOW-06): Tính stale_narration_slide_ids (so narration_source_hash) và dùng chung
    # helper hạn mức miễn phí ngày trên tài khoản.
    # TODO(PR-FLOW-13): Tính missing_inputs, missing_outputs bằng standards_check.py.
    return LectureDetail(
        **to_lecture_summary(lecture).model_dump(),
        include_images=lecture.include_images,
        teaching_goals=lecture.teaching_goals,
        objectives=lecture.objectives,
        source_page_start=lecture.source_page_start,
        source_page_end=lecture.source_page_end,
        curriculum_item_id=lecture.curriculum_item_id,
        source_lecture_id=lecture.source_lecture_id,
        outline=lecture.outline_json,
        outline_outdated=False,
        deck=deck,
        slides_outdated=False,
        has_previous_deck=lecture.deck_previous_json is not None,
        content_version=lecture.content_version,
        render_options=lecture.render_options,
        latest_video=latest_video,
        missing_narration_slide_ids=[
            slide.slide_id for slide in (deck.slides if deck else []) if not slide.narration_script
        ],
        narration_previews_left=_daily_narration_previews_left(owner),
        share_token=lecture.share_token,
    )
