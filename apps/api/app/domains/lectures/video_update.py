"""Phí dựng video và phần phải làm lại khi slide đã đổi (spec/11, "Cập nhật video").

/estimate và start_run dùng chung các hàm này, nên số báo trước luôn bằng số bị trừ.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus, RunKind
from app.domains.lectures.narration import audio_hash, is_stale
from app.domains.lectures.schemas import VideoCustomization, VideoUpdatePlan
from app.media.slide_spec import SlideDeckSpec


def slides_without_fresh_narration(deck: SlideDeckSpec) -> list[str]:
    """Slide còn thiếu lời đọc hoặc lời đọc đã cũ. Còn slide như vậy thì chưa dựng được video."""
    return [s.slide_id for s in deck.slides if not s.narration_script or is_stale(s)]


async def _voiced_in_latest_video(
    db: AsyncSession, lecture: Lecture
) -> dict[str, str | None] | None:
    """slide_id → audio_hash trong video thành công gần nhất. Chưa có video thì None."""
    # Chỉ lấy cột: bản ghi đã nạp trong session có thể là bản trước khi video dựng xong.
    row = (
        await db.execute(
            select(LectureJob.deck_snapshot)
            .where(
                LectureJob.lecture_id == lecture.id,
                LectureJob.kind == RunKind.VIDEO,
                LectureJob.status == LectureJobStatus.COMPLETED,
                LectureJob.video_key.is_not(None),
            )
            .order_by(LectureJob.created_at.desc())
            .limit(1)
        )
    ).first()
    if row is None:
        return None
    slides = (row.deck_snapshot or {}).get("slides", [])
    return {slide.get("slide_id"): slide.get("audio_hash") for slide in slides}


async def plan_video_update(
    db: AsyncSession, lecture: Lecture, video: VideoCustomization
) -> VideoUpdatePlan | None:
    """Phần phải làm lại nếu dựng ngay với giọng trong `video`. Chưa có video nào thì None.

    So với video gần nhất chứ không xem file âm thanh đã có, nên nghe thử trước không làm đổi phí.
    """
    voiced = await _voiced_in_latest_video(db, lecture)
    if voiced is None or lecture.deck_json is None:
        return None
    deck = SlideDeckSpec.model_validate(lecture.deck_json)
    revoice = [
        slide.slide_id
        for slide in deck.slides
        if voiced.get(slide.slide_id)
        != audio_hash(
            slide.narration_script,
            voice=video.voice,
            language=lecture.language,
            speech_rate=video.speech_rate,
        )
    ]
    cost = settings.COST_VIDEO_UPDATE_BASE + settings.COST_VIDEO_UPDATE_PER_SLIDE * len(revoice)
    return VideoUpdatePlan(
        rewrite_slide_ids=slides_without_fresh_narration(deck),
        revoice_slide_ids=revoice,
        cost=min(cost, settings.COST_VIDEO_EXPORT),
    )


def video_cost(plan: VideoUpdatePlan | None) -> int:
    """Phí dựng video: lần đầu thu COST_VIDEO_EXPORT, các lần sau thu phí cập nhật."""
    return plan.cost if plan else settings.COST_VIDEO_EXPORT
