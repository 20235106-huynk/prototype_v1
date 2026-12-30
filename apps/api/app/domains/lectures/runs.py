"""Mở, dừng và hoàn tiền cho một lần chạy AI của bài giảng.

Mọi lần chạy có tính phí của bài giảng đều đi qua `start_run`; phí tính ở `_run_cost`.
Tên job trong hàng đợi là `run_<kind>` (xem app/workers/runs/).
"""

import logging
from collections.abc import Sequence
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.redis import get_arq_pool, publish_lecture_event
from app.domains.auth.models import User
from app.domains.credits.service import CreditService
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.pricing import (
    check_expected_cost,
    cost_within_quota,
    free_runs_left,
    video_cost,
)
from app.domains.lectures.schemas import ConflictDetail, RenderOptions, VideoCustomization
from app.domains.lectures.source import lesson_sections, video_input_hash
from app.domains.lectures.video_update import plan_video_update, slides_without_fresh_narration
from app.domains.materials.models import IndexingStatus, LearningMaterial
from app.domains.materials.parser import pages_in, to_ranges
from app.domains.pronunciations.service import load_user_pronunciations
from app.domains.pronunciations.text import PronunciationEntry, serialize_pronunciations
from app.media.remotion_client import RemotionClient
from app.media.slide_spec import SlideDeckSpec, video_slides

logger = logging.getLogger(__name__)

# Lần chạy ở ba trạng thái này đã kết thúc; còn lại là đang hoạt động.
FINISHED_STATUSES = frozenset(
    {LectureJobStatus.COMPLETED, LectureJobStatus.FAILED, LectureJobStatus.CANCELLED}
)


def queue_job_id(job_id: UUID) -> str:
    """Mã của lần chạy trong hàng đợi ARQ, để tra được nó trên Redis."""
    return f"run:{job_id}"


def conflict(
    code: Literal[
        "run_active",
        "content_locked",
        "version_conflict",
        "not_ready",
        "narration_not_ready",
        "curriculum_unavailable",
        "term_not_found",
        "sentence_not_found",
    ],
    message: str,
    slide_ids: list[str] | None = None,
) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=ConflictDetail(code=code, message=message, slide_ids=slide_ids).model_dump(),
    )


async def _missing_pages(db: AsyncSession, lecture: Lecture) -> str | None:
    """AI chỉ lên dàn ý được khi mọi trang trong khoảng của bài đã đọc và có chữ."""
    if not lecture.material_id:
        return "Bài giảng chưa có học liệu."
    has_text = bool(await lesson_sections(db, lecture))
    start, end = lecture.source_page_start, lecture.source_page_end
    if start is None or end is None:
        if has_text:
            return None
        return "Tài liệu chưa được đọc trang nào. Hãy chọn khoảng trang và đọc trước."

    pages_read = await db.scalar(
        select(LearningMaterial.pages_read).where(LearningMaterial.id == lecture.material_id)
    )
    if has_text and not pages_read:
        return None  # Tài liệu tải lên trước khi có pages_read: đã đọc cả file.
    unread = to_ranges(set(range(start, end + 1)) - pages_in(pages_read or []))
    if unread:
        return (
            f"Chưa đọc trang {_page_list(unread)} của tài liệu. "
            "Hãy mở bước Chuẩn bị và bấm Lưu thông tin để đọc các trang này."
        )
    return None if has_text else f"Trang {start}–{end} không có chữ nào. Hãy chọn trang khác."


async def _last_reading(db: AsyncSession, lecture: Lecture) -> tuple[IndexingStatus, str | None]:
    """Trạng thái và lỗi của lần đọc tài liệu gần nhất. Bài không có tài liệu thì coi như ready."""
    row = await db.execute(
        select(LearningMaterial.indexing_status, LearningMaterial.indexing_error).where(
            LearningMaterial.id == lecture.material_id
        )
    )
    return row.tuples().one_or_none() or (IndexingStatus.READY, None)


def _page_list(ranges: list[dict[str, int]]) -> str:
    """Ví dụ "84, 86–88"."""
    return ", ".join(
        str(r["page_start"])
        if r["page_start"] == r["page_end"]
        else f"{r['page_start']}–{r['page_end']}"
        for r in ranges
    )


async def _missing_step(
    db: AsyncSession, lecture: Lecture, kind: RunKind, run_input: dict[str, Any]
) -> str | None:
    """Bước còn thiếu trước khi được chạy `kind` (spec/11, mục 4.1). Đủ rồi thì trả None."""
    if kind in (RunKind.OUTLINE, RunKind.SLIDES):
        reading, error = await _last_reading(db, lecture)
        if reading == IndexingStatus.PROCESSING:
            return "Hệ thống đang đọc tài liệu của bài. Bạn đợi đọc xong rồi thử lại."
    if kind == RunKind.OUTLINE or (kind == RunKind.SLIDES and run_input.get("propose_outline")):
        missing = await _missing_pages(db, lecture)
        # Lần đọc thêm trang bị lỗi không cản bài chỉ dùng các trang đã đọc xong.
        if missing and reading == IndexingStatus.FAILED:
            return f"Chưa đọc được tài liệu: {error} Hãy mở bước Chuẩn bị và bấm Đọc lại."
        return missing
    if kind == RunKind.SLIDES:
        return None if lecture.outline_json else "Bài giảng chưa có dàn ý."
    return None if lecture.status == LectureStatus.SLIDES_READY else "Bài giảng chưa có slide."


def _video_options(run_input: dict[str, Any] | None) -> VideoCustomization:
    return VideoCustomization.model_validate((run_input or {}).get("video", {}))


async def _run_cost(
    db: AsyncSession,
    lecture: Lecture,
    job: LectureJob,
    pronunciations: Sequence[PronunciationEntry] = (),
) -> int:
    """Phí của lần chạy, tính cùng cách với /estimate.

    Gọi khi đang khóa dòng user, để các yêu cầu cùng lúc không cùng dùng lượt miễn phí cuối.
    """
    match job.kind:
        case RunKind.OUTLINE | RunKind.NARRATION:
            free_left = await free_runs_left(db, user_id=lecture.user_id, kind=job.kind)
            return cost_within_quota(free_left)
        case RunKind.SLIDES:
            return settings.COST_SLIDE_GENERATION
        case RunKind.SLIDE_REWRITE:
            return settings.COST_SLIDE_REWRITE
        case RunKind.IMAGE:
            return settings.COST_IMAGE_PER_SLIDE * len(job.run_input["prompts"])
        case RunKind.VIDEO:
            return video_cost(
                await plan_video_update(
                    db, lecture, _video_options(job.run_input), pronunciations
                )
            )


def _snapshot_video_input(
    job: LectureJob,
    lecture: Lecture,
    pronunciations: Sequence[PronunciationEntry] = (),
) -> None:
    """Chụp slide và tùy chọn vào lần chạy, để sửa bài trong lúc dựng không ảnh hưởng video."""
    deck = SlideDeckSpec.model_validate(lecture.deck_json)
    if not video_slides(deck):
        raise conflict(
            "not_ready",
            "Tất cả slide đang bị ẩn khỏi video. Hãy hiện ít nhất một slide trước khi dựng video.",
        )
    if unready := slides_without_fresh_narration(deck):
        raise conflict(
            "narration_not_ready",
            f"Còn {len(unready)} slide thiếu lời đọc hoặc lời đọc đã cũ.",
            unready,
        )
    options = RenderOptions.model_validate(lecture.render_options or {})
    options.video = _video_options(job.run_input)
    job.deck_snapshot = lecture.deck_json
    job.render_options = options.model_dump(mode="json")
    job.run_input = (job.run_input or {}) | {
        "language": lecture.language,
        "pronunciations": serialize_pronunciations(pronunciations),
    }
    job.input_hash = video_input_hash(deck, options, lecture.language, pronunciations)


async def start_run(
    db: AsyncSession,
    *,
    lecture_id: UUID,
    kind: RunKind,
    target_slide_ids: list[str] | None = None,
    run_input: dict[str, Any] | None = None,
    expected_cost: int | None = None,
) -> LectureJob:
    """Tạo lần chạy, trừ credit rồi đưa vào hàng đợi. Trả về lần chạy vừa tạo.

    `expected_cost` là số credit giáo viên vừa đồng ý. Phí thật khác đi thì 409.

    Hàm này commit `db`. Bài đang có lần chạy khác hoặc chưa đủ điều kiện thì 409, thiếu credit
    thì 402, không vào được hàng đợi thì 503; cả ba trường hợp đều không mất credit.
    """
    job = LectureJob(
        lecture_id=lecture_id, kind=kind, target_slide_ids=target_slide_ids, run_input=run_input
    )
    try:
        await _charge_and_add(db, job, expected_cost)
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    try:
        pool = await get_arq_pool()
        await pool.enqueue_job(f"run_{kind.value}", str(job.id), _job_id=queue_job_id(job.id))
    except Exception as error:
        logger.exception("Could not enqueue run %s", job.id)
        await refund_failed_run(db, job_id=job.id, reason="Không đưa được vào hàng đợi.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Hệ thống đang bận, chưa chạy được. Bạn không bị trừ credit.",
        ) from error
    return job


async def _charge_and_add(db: AsyncSession, job: LectureJob, expected_cost: int | None) -> None:
    """Kiểm tra điều kiện, tính phí, thêm `job` vào DB và trừ credit. Bên gọi commit."""
    # Khóa dòng user trước khi tạo job. Khóa ngoại của job cũng giữ dòng user, nên tạo job trước
    # thì hai yêu cầu cùng lúc sẽ chờ nhau (deadlock).
    await db.execute(
        select(User.id)
        .join(Lecture, Lecture.user_id == User.id)
        .where(Lecture.id == job.lecture_id)
        .with_for_update(of=User)
    )
    # Xét trước khi đọc bài: lần chạy khác vừa xong thì bài đọc sau đó đã có kết quả của nó.
    active_run = await db.scalar(
        select(LectureJob.id).where(
            LectureJob.lecture_id == job.lecture_id, LectureJob.status.not_in(FINISHED_STATUSES)
        )
    )
    if active_run is not None:
        raise conflict("run_active", "Bài giảng đang có một lần chạy khác.")
    # Đọc lại sau khi có khóa, vì bản route đã nạp có thể cũ.
    lecture = await db.scalar(
        select(Lecture)
        .where(Lecture.id == job.lecture_id)
        .execution_options(populate_existing=True)
    )
    if lecture is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bài giảng."
        )
    if missing := await _missing_step(db, lecture, job.kind, job.run_input or {}):
        raise conflict("not_ready", missing)

    job.user_id = lecture.user_id
    pronunciations: list[PronunciationEntry] = (
        await load_user_pronunciations(db, lecture.user_id)
        if job.kind == RunKind.VIDEO
        else []
    )
    job.credit_cost = cost = await _run_cost(db, lecture, job, pronunciations)
    if job.kind == RunKind.VIDEO:
        _snapshot_video_input(job, lecture, pronunciations)
    check_expected_cost(cost, expected_cost)
    db.add(job)
    await db.flush()
    if cost > 0:
        await CreditService.charge_for_job(
            db,
            user_id=lecture.user_id,
            lecture_job_id=job.id,
            cost=cost,
            description=f"Run: {job.kind.value}",
        )


async def _lock_run(db: AsyncSession, *, lecture_id: UUID, job_id: UUID) -> LectureJob:
    job = await db.scalar(
        select(LectureJob)
        .where(LectureJob.id == job_id, LectureJob.lecture_id == lecture_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy lần chạy."
        )
    return job


async def _stop_render(job: LectureJob) -> bool:
    """Báo renderer bỏ video đang dựng. Trả True nếu video đó còn chờ tới lượt."""
    if settings.RENDERER_ENGINE != "remotion":
        return False
    try:
        return await RemotionClient(str(job.id)).cancel()
    except Exception:
        # Lần chạy vẫn bị dừng nên worker sẽ ngắt kết nối, lúc đó renderer tự bỏ video.
        logger.warning("Could not cancel render of run %s", job.id, exc_info=True)
        return False


def _drop_draft(job: LectureJob) -> None:
    """Bản nháp slide chỉ để chạy lại. Bản chụp của video thì giữ, vì là đầu vào của lần chạy."""
    if job.kind == RunKind.SLIDES:
        job.deck_snapshot = None


async def cancel_run(db: AsyncSession, *, lecture_id: UUID, job_id: UUID) -> LectureJob:
    """Dừng một lần chạy. Hàm này commit `db`. Lần chạy đã kết thúc thì trả nguyên.

    Còn trong hàng đợi, hoặc đang chờ tự chạy lại sau lỗi tạm thời (cũng là queued), thì hoàn đủ;
    đã bắt đầu thì không hoàn. Riêng video chưa đọc giọng mới và còn chờ tới lượt ở renderer thì
    vẫn hoàn đủ; không hỏi được renderer thì không hoàn.
    """
    job = await _lock_run(db, lecture_id=lecture_id, job_id=job_id)
    was_waiting = False
    if job.kind == RunKind.VIDEO and job.status == LectureJobStatus.ASSEMBLING_VIDEO:
        # Renderer có thể trả lời chậm nên nhả khóa rồi mới hỏi. Trong lúc đó lần chạy có thể đã
        # đổi, vì vậy khóa và đọc lại từ đầu.
        user_id, cost = job.user_id, job.credit_cost
        voiced = (job.run_input or {}).get("voiced")
        await db.commit()
        was_waiting = await _stop_render(job)
        try:
            job = await _lock_run(db, lecture_id=lecture_id, job_id=job_id)
        except HTTPException:
            # Lần bấm Dừng kia đã đặt cancelled mà không hoàn, rồi bài bị xóa: vẫn phải hoàn.
            if was_waiting and not voiced and cost > 0:
                await CreditService.refund_for_job(
                    db,
                    user_id=user_id,
                    lecture_job_id=job_id,
                    amount=cost,
                    reason="Giáo viên dừng khi còn chờ.",
                    job_deleted=True,
                )
                await db.commit()
            raise

    refund_waiting_video = was_waiting and not (job.run_input or {}).get("voiced")
    # Bấm Dừng hai lần cùng lúc: renderer chỉ báo "còn chờ" cho một lần, còn lần kia có thể đặt
    # cancelled trước. Khi đó vẫn phải hoàn; refund_for_job chỉ hoàn một lần cho mỗi lần chạy.
    refund_is_missing = job.status == LectureJobStatus.CANCELLED and refund_waiting_video
    if job.status in FINISHED_STATUSES and not refund_is_missing:
        # commit chứ không rollback: chỉ để nhả khóa, rollback làm `job` hết hạn.
        await db.commit()
        return job

    refundable = job.status == LectureJobStatus.QUEUED or refund_waiting_video
    refunded = job.credit_cost if refundable else 0
    job.status = LectureJobStatus.CANCELLED
    _drop_draft(job)
    if refunded > 0:
        await CreditService.refund_for_job(
            db,
            user_id=job.user_id,
            lecture_job_id=job.id,
            amount=refunded,
            reason="Giáo viên dừng khi còn chờ.",
        )
    await db.commit()

    try:
        await publish_lecture_event(
            str(lecture_id),
            "cancelled",
            {
                "job_id": str(job.id),
                "kind": job.kind.value,
                "status": job.status.value,
                "refunded": refunded,
            },
        )
    except Exception:
        # Đã dừng xong; web vẫn thấy khi tải lại bài.
        logger.warning("Could not publish cancellation of run %s", job.id, exc_info=True)
    return job


async def refund_failed_run(
    db: AsyncSession, *, job_id: UUID, reason: str, stale_before: datetime | None = None
) -> bool:
    """Đặt lần chạy thành failed và hoàn đúng phí của nó. Hàm này commit `db`.

    Lần chạy đã kết thúc thì không đổi gì và trả False, nên gọi nhiều lần vẫn chỉ hoàn một lần.
    `reason` hiện cho giáo viên xem. Có `stale_before` thì chỉ thu hồi khi updated_at vẫn cũ hơn
    mốc đó, phòng khi worker vừa bắt đầu chạy job.
    """
    job = await db.scalar(
        select(LectureJob)
        .where(LectureJob.id == job_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if job is None or job.status in FINISHED_STATUSES:
        await db.rollback()
        return False
    if stale_before is not None and job.updated_at >= stale_before:
        await db.rollback()
        return False

    job.status = LectureJobStatus.FAILED
    _drop_draft(job)
    job.error_message = reason
    if job.credit_cost > 0:
        await CreditService.refund_for_job(
            db,
            user_id=job.user_id,
            lecture_job_id=job.id,
            amount=job.credit_cost,
            reason=reason,
        )
    await db.commit()

    try:
        await publish_lecture_event(
            str(job.lecture_id),
            "failed",
            {
                "job_id": str(job.id),
                "kind": job.kind.value,
                "status": job.status.value,
                "error": reason,
            },
        )
    except Exception:
        # Đã hoàn tiền xong; web vẫn thấy lỗi khi tải lại bài.
        logger.warning("Could not publish failure of run %s", job.id, exc_info=True)
    return True
