"""Bước gửi học sinh: lời đọc, nghe thử, dựng video và tải video."""

from functools import partial

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import limit_ai_run
from app.core.storage import get_private_storage
from app.domains.lectures.access import get_owned_lecture, get_viewable_lecture
from app.domains.lectures.deck_editing import deck_of, find_slide
from app.domains.lectures.lecture_view import latest_video_run
from app.domains.lectures.models import Lecture, RunKind
from app.domains.lectures.narration import (
    first_sentence_with_term,
    list_scene_audio,
    preview,
    slides_to_narrate,
)
from app.domains.lectures.runs import conflict, start_run
from app.domains.lectures.schemas import (
    CreateVideoRequest,
    LectureRun,
    NarrationPreviewRequest,
    NarrationPreviewResponse,
    NarrationRequest,
    RunAccepted,
    SceneAudioResponse,
)
from app.domains.pronunciations.text import PronunciationEntry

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
        run_input={"overwrite_slide_ids": body.overwrite_slide_ids},
        expected_cost=body.expected_cost,
    )
    return RunAccepted(job=LectureRun.model_validate(job))


@router.post("/{lecture_id}/narration/preview", response_model=NarrationPreviewResponse)
async def preview_narration(
    body: NarrationPreviewRequest,
    request: Request,
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> NarrationPreviewResponse:
    """Nghe thử lời đọc của một slide hoặc một câu (0 credit trong hạn mức ngày)."""
    slide = find_slide(deck_of(lecture), body.slide_id)
    if not slide.narration_script:
        raise conflict("narration_not_ready", "Slide này chưa có lời đọc.", [slide.slide_id])
    if body.trial is not None:
        sentence = first_sentence_with_term(slide.narration_script, body.trial.term)
        if sentence is None:
            raise conflict(
                "term_not_found",
                f'Lời đọc của slide này không chứa từ "{body.trial.term}".',
                [slide.slide_id],
            )
        target_slide = slide.model_copy(update={"narration_script": sentence})
        trial_entry: PronunciationEntry | None = PronunciationEntry(
            term=body.trial.term, reading=body.trial.reading
        )
    else:
        target_slide = slide
        trial_entry = None
    # Nghe lại đoạn đã lưu không tốn gì, nên chỉ lượt đọc mới tính vào giới hạn mỗi phút.
    url = await preview(
        db,
        lecture,
        target_slide,
        voice=body.voice,
        speech_rate=body.speech_rate,
        expected_cost=body.expected_cost,
        before_tts=partial(limit_ai_run, request),
        trial=trial_entry,
        sentence=body.sentence,
        reread=body.reread,
    )
    return NarrationPreviewResponse(slide_id=body.slide_id, audio_url=url)


@router.get("/{lecture_id}/narration/audio", response_model=SceneAudioResponse)
async def get_narration_audio(
    voice: str = Query(default="vi-female-1", max_length=64),
    speech_rate: float = Query(default=1.0, ge=0.75, le=1.35),
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> SceneAudioResponse:
    """Trả danh sách giọng đọc đã lưu cho từng slide theo giọng và tốc độ đang chọn."""
    deck = deck_of(lecture)
    if deck is None:
        raise conflict("not_ready", "Bài giảng chưa có slide.")
    scenes = await list_scene_audio(db, lecture, deck, voice=voice, speech_rate=speech_rate)
    return SceneAudioResponse(scenes=scenes)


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
    """Dựng video từ bản chụp slide hiện tại. Bài đã có video thì chỉ thu phí cập nhật."""
    job = await start_run(
        db,
        lecture_id=lecture.id,
        kind=RunKind.VIDEO,
        run_input={"video": body.model_dump(mode="json", exclude={"expected_cost"})},
        expected_cost=body.expected_cost,
    )
    return RunAccepted(job=LectureRun.model_validate(job))


@router.get("/{lecture_id}/video.mp4", response_class=RedirectResponse)
async def download_video(lecture: Lecture = Depends(get_viewable_lecture)) -> RedirectResponse:
    """Tải video mới nhất: chuyển hướng sang URL có hạn, để API không phải nạp cả video vào RAM."""
    run = latest_video_run(lecture)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Bài giảng chưa có video."
        )
    return RedirectResponse(
        await get_private_storage().get_signed_url(run.video_key),
        headers={"Cache-Control": "no-store"},
    )
