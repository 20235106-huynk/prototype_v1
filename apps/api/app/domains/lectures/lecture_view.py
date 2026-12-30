"""Đổi bản ghi Lecture (đã nạp kèm jobs) thành dữ liệu trả về cho web."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import get_private_storage
from app.domains.auth.models import User
from app.domains.curricula.models import CurriculumItem
from app.domains.lectures.composer import UNREADABLE_MARKS
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus
from app.domains.lectures.narration import is_stale
from app.domains.lectures.packs import resolve_subject_pack
from app.domains.lectures.pricing import free_previews_left
from app.domains.lectures.run_duration import typical_run_seconds
from app.domains.lectures.runs import FINISHED_STATUSES
from app.domains.lectures.schemas import (
    LectureDetail,
    LectureRun,
    LectureSummary,
    LectureVideo,
    RenderOptions,
    SlideUncheckedTerms,
    SourceSection,
)
from app.domains.lectures.source import (
    lesson_sections,
    outline_source_hash,
    slides_source_hash,
    video_input_hash,
)
from app.domains.lectures.standards_check import find_missing_inputs, find_missing_outputs
from app.domains.pronunciations.service import load_user_pronunciations
from app.domains.pronunciations.text import find_unusual_terms
from app.media.slide_spec import SlideDeckSpec, video_slides
from app.media.slide_urls import fill_media_urls


def latest_video_run(lecture: Lecture) -> LectureJob | None:
    """Lần dựng video thành công gần nhất, lấy từ `lecture.jobs` đã nạp."""
    videos = (job for job in lecture.jobs if job.has_video)
    return max(videos, key=lambda job: job.created_at, default=None)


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
        has_video=latest_video_run(lecture) is not None,
        active_run=LectureRun.model_validate(active) if active else None,
        last_failed_run=LectureRun.model_validate(failed) if failed else None,
        created_at=lecture.created_at,
        updated_at=lecture.updated_at,
    )


async def _curriculum_id(db: AsyncSession, item_id: UUID | None) -> UUID | None:
    if item_id is None:
        return None
    return await db.scalar(
        select(CurriculumItem.curriculum_id).where(CurriculumItem.id == item_id)
    )


async def to_lecture_detail(
    db: AsyncSession, lecture: Lecture, owner: User | None = None
) -> LectureDetail:
    """Toàn bộ một bài giảng. Truyền `owner` để tính lượt nghe thử mà không lazy-load quan hệ."""
    deck = SlideDeckSpec.model_validate(lecture.deck_json) if lecture.deck_json else None
    if deck:
        await fill_media_urls(deck)

    video_run = latest_video_run(lecture)
    latest_video = None
    if video_run:
        latest_video = LectureVideo(
            job_id=video_run.id,
            video_url=await get_private_storage().get_signed_url(video_run.video_key),
            created_at=video_run.created_at,
            chapters=video_run.video_chapters or [],
        )

    missing_inputs: list[str] = []
    missing_outputs: list[str] = []
    sections = await lesson_sections(db, lecture)
    if sections or deck:
        pack = await resolve_subject_pack(db, lecture.subject_pack, user_id=lecture.user_id)
        if sections:
            text = "\n\n".join(section.content for section in sections)
            missing_inputs = find_missing_inputs(pack.standards, text)
        if deck:
            missing_outputs = find_missing_outputs(pack.standards, deck)

    options = RenderOptions.model_validate(lecture.render_options or {})
    summary = to_lecture_summary(lecture)
    typical_seconds = None
    if summary.active_run:
        typical_seconds = await typical_run_seconds(db, summary.active_run.kind)
    shown_in_video = video_slides(deck) if deck else []
    pronunciations = (
        await load_user_pronunciations(db, lecture.user_id) if deck is not None else []
    )
    unchecked_terms = [
        SlideUncheckedTerms(slide_id=slide.slide_id, terms=terms)
        for slide in shown_in_video
        if slide.narration_script
        and (terms := find_unusual_terms(slide.narration_script, pronunciations))
    ]
    return LectureDetail(
        **summary.model_dump(),
        source_sections=[SourceSection.model_validate(section) for section in sections],
        active_run_typical_seconds=typical_seconds,
        include_images=lecture.include_images,
        teaching_goals=lecture.teaching_goals,
        objectives=lecture.objectives,
        lesson_type_id=lecture.lesson_type_id,
        activity_minutes=lecture.activity_minutes,
        ability_level=lecture.ability_level,
        pack_options=lecture.pack_options,
        source_page_start=lecture.source_page_start,
        source_page_end=lecture.source_page_end,
        curriculum_item_id=lecture.curriculum_item_id,
        curriculum_id=await _curriculum_id(db, lecture.curriculum_item_id),
        source_lecture_id=lecture.source_lecture_id,
        outline=lecture.outline_json,
        outline_outdated=lecture.outline_json is not None
        and lecture.outline_source_hash != outline_source_hash(lecture),
        deck=deck,
        slides_outdated=deck is not None
        and lecture.outline_json is not None
        and lecture.slides_source_hash != slides_source_hash(lecture.outline_json),
        has_previous_deck=lecture.deck_previous_json is not None,
        content_version=lecture.content_version,
        render_options=lecture.render_options,
        latest_video=latest_video,
        video_outdated=video_run is not None
        and deck is not None
        and video_run.input_hash
        != video_input_hash(deck, options, lecture.language, pronunciations),
        missing_narration_slide_ids=[
            slide.slide_id for slide in shown_in_video if not slide.narration_script
        ],
        stale_narration_slide_ids=[
            slide.slide_id for slide in shown_in_video if is_stale(slide)
        ],
        symbol_narration_slide_ids=[
            slide.slide_id
            for slide in shown_in_video
            if UNREADABLE_MARKS.search(slide.narration_script)
        ],
        unchecked_terms=unchecked_terms,
        narration_previews_left=free_previews_left(owner),
        share_token=lecture.share_token,
        missing_inputs=missing_inputs,
        missing_outputs=missing_outputs,
    )
