"""Bước gửi học sinh: lời đọc, nghe thử, dựng video và tải video."""

from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import limit_ai_run
from app.core.storage import get_storage
from app.domains.lectures.access import get_owned_lecture, get_viewable_lecture
from app.domains.lectures.deck_editing import deck_of, find_slide
from app.domains.lectures.lecture_view import latest_video_run
from app.domains.lectures.models import Lecture, RunKind
from app.domains.lectures.narration import preview, slides_to_narrate
from app.domains.lectures.runs import conflict, start_run
from app.domains.lectures.schemas import (
    CreateVideoRequest,
    LectureRun,
    NarrationPreviewRequest,
    NarrationPreviewResponse,
    NarrationRequest,
    RunAccepted,
)

router = APIRouter(prefix="/lectures", tags=["Lectures: video"])


@router.post(
    "/{lecture_id}/narration",
    response_model=RunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit_ai_run)],
)
async def create_narration(
    body: NarrationRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """AI viết lời đọc cho slide còn thiếu hoặc đã cũ (0 credit trong hạn mức ngày)."""
    deck = deck_of(lecture)
    if deck and not slides_to_narrate(deck, set(body.overwrite_slide_ids)):
        raise conflict("not_ready", "Không còn slide nào cần AI viết lời đọc.")
    job = await start_run(
        db,
        lecture_id=lecture.id,
        kind=RunKind.NARRATION,
        cost=None,
        run_input={"overwrite_slide_ids": body.overwrite_slide_ids},
    )
    return RunAccepted(job=LectureRun.model_validate(job))


@router.post(
    "/{lecture_id}/narration/preview",
    response_model=NarrationPreviewResponse,
    dependencies=[Depends(limit_ai_run)],
)
async def preview_narration(
    body: NarrationPreviewRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> NarrationPreviewResponse:
    """Nghe thử lời đọc của một slide (0 credit trong hạn mức ngày)."""
    slide = find_slide(deck_of(lecture), body.slide_id)
    if not slide.narration_script:
        raise conflict("narration_not_ready", "Slide này chưa có lời đọc.", [slide.slide_id])
    url = await preview(db, lecture, slide, voice=body.voice, speech_rate=body.speech_rate)
    return NarrationPreviewResponse(slide_id=body.slide_id, audio_url=url)


@router.post(
    "/{lecture_id}/videos",
    response_model=RunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit_ai_run)],
)
async def create_video(
    body: CreateVideoRequest,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> RunAccepted:
    """Dựng video từ bản chụp slide hiện tại."""
    # TODO(PR-FLOW-07): Bài đã có video thì thu phí cập nhật theo số slide phải đọc lại giọng.
    job = await start_run(
        db,
        lecture_id=lecture.id,
        kind=RunKind.VIDEO,
        cost=settings.COST_VIDEO_EXPORT,
        run_input={"video": body.model_dump(mode="json")},
    )
    return RunAccepted(job=LectureRun.model_validate(job))


@router.get("/{lecture_id}/video.mp4", response_class=Response)
async def download_video(lecture: Lecture = Depends(get_viewable_lecture)) -> Response:
    """Tải video mới nhất."""
    # TODO(PR-FLOW-08): Chuyển hướng sang URL có hạn, để API không phải nạp cả video vào RAM.
    run = latest_video_run(lecture)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Bài giảng chưa có video."
        )
    filename = quote(f"{lecture.title}.mp4")
    return Response(
        await get_storage().download_bytes(run.video_key),
        media_type="video/mp4",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )
