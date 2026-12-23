"""Mở, dừng và hoàn tiền cho một lần chạy AI của bài giảng.

Mọi lần trừ credit cho bài giảng đều đi qua `start_run`. Chưa route nào gọi.
Tên job trong hàng đợi là `run_<kind>` (xem app/workers/runs/).
"""

import logging
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
from app.domains.lectures.pricing import cost_within_quota, free_runs_left
from app.domains.lectures.schemas import ConflictDetail
from app.domains.lectures.source import lesson_sections, narration_source_hash
from app.domains.materials.models import LearningMaterial
from app.domains.materials.parser import pages_in, to_ranges
from app.media.slide_spec import SlideDeckSpec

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
        "run_active", "content_locked", "version_conflict", "not_ready", "narration_not_ready"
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
    # TODO(PR-PIPE-02): Tài liệu phải đọc xong (indexing_status = ready).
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
    if kind == RunKind.OUTLINE or (kind == RunKind.SLIDES and run_input.get("propose_outline")):
        return await _missing_pages(db, lecture)
    if kind == RunKind.SLIDES:
        return None if lecture.outline_json else "Bài giảng chưa có dàn ý."
    return None if lecture.status == LectureStatus.SLIDES_READY else "Bài giảng chưa có slide."


def _snapshot_deck(job: LectureJob, lecture: Lecture) -> None:
    """Chụp slide vào lần chạy, để sửa slide trong lúc dựng không ảnh hưởng video."""
    deck = SlideDeckSpec.model_validate(lecture.deck_json)
    unready = [
        slide.slide_id
        for slide in deck.slides
        if not slide.narration_script or slide.narration_source_hash != narration_source_hash(slide)
    ]
    if unready:
        raise conflict(
            "narration_not_ready",
            f"Còn {len(unready)} slide thiếu lời đọc hoặc lời đọc đã cũ.",
            unready,
        )
    job.deck_snapshot = lecture.deck_json


async def start_run(
    db: AsyncSession,
    *,
    lecture_id: UUID,
    kind: RunKind,
    cost: int | None,
    target_slide_ids: list[str] | None = None,
    run_input: dict[str, Any] | None = None,
) -> LectureJob:
    """Tạo lần chạy, trừ credit rồi đưa vào hàng đợi. Trả về lần chạy vừa tạo.

    `cost` là None thì tính theo hạn mức miễn phí ngày của `kind` (dàn ý, lời đọc).

    Hàm này commit `db`. Bài đang có lần chạy khác hoặc chưa đủ điều kiện thì 409, thiếu credit
    thì 402, không vào được hàng đợi thì 503; cả ba trường hợp đều không mất credit.
    """
    try:
        job = await _create_paid_run(
            db,
            lecture_id=lecture_id,
            kind=kind,
            cost=cost,
            target_slide_ids=target_slide_ids,
            run_input=run_input,
        )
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


async def _create_paid_run(
    db: AsyncSession,
    *,
    lecture_id: UUID,
    kind: RunKind,
    cost: int | None,
    target_slide_ids: list[str] | None,
    run_input: dict[str, Any] | None,
) -> LectureJob:
    # Khóa dòng user trước khi tạo job. Khóa ngoại của job cũng giữ dòng user, nên tạo job trước
    # thì hai yêu cầu cùng lúc sẽ chờ nhau (deadlock).
    await db.execute(
        select(User.id)
        .join(Lecture, Lecture.user_id == User.id)
        .where(Lecture.id == lecture_id)
        .with_for_update(of=User)
    )
    # Đọc lại sau khi có khóa, vì bản route đã nạp có thể cũ.
    lecture = await db.scalar(
        select(Lecture).where(Lecture.id == lecture_id).execution_options(populate_existing=True)
    )
    if lecture is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bài giảng."
        )
    active_run = await db.scalar(
        select(LectureJob.id).where(
            LectureJob.lecture_id == lecture_id, LectureJob.status.not_in(FINISHED_STATUSES)
        )
    )
    if active_run is not None:
        raise conflict("run_active", "Bài giảng đang có một lần chạy khác.")
    if missing := await _missing_step(db, lecture, kind, run_input or {}):
        raise conflict("not_ready", missing)
    if cost is None:
        # Đếm khi đang khóa dòng user, để các yêu cầu cùng lúc không cùng dùng lượt miễn phí cuối.
        cost = cost_within_quota(await free_runs_left(db, user_id=lecture.user_id, kind=kind))

    job = LectureJob(
        lecture_id=lecture_id,
        user_id=lecture.user_id,
        kind=kind,
        credit_cost=cost,
        target_slide_ids=target_slide_ids,
        run_input=run_input,
    )
    if kind == RunKind.VIDEO:
        _snapshot_deck(job, lecture)
    db.add(job)
    await db.flush()
    if cost > 0:
        await CreditService.charge_for_job(
            db,
            user_id=lecture.user_id,
            lecture_job_id=job.id,
            cost=cost,
            description=f"Run: {kind.value}",
        )
    return job


async def cancel_run(db: AsyncSession, *, lecture_id: UUID, job_id: UUID) -> LectureJob:
    """Dừng một lần chạy. Hàm này commit `db`. Lần chạy đã kết thúc thì trả nguyên.

    Còn trong hàng đợi thì hoàn đủ, đã bắt đầu thì không hoàn.
    """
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
    if job.status in FINISHED_STATUSES:
        # commit chứ không rollback: chỉ để nhả khóa, rollback làm `job` hết hạn.
        await db.commit()
        return job

    # TODO(PR-FLOW-07): Video còn chờ ở renderer cũng hoàn đủ, và gửi tín hiệu hủy sang renderer.
    refunded = job.credit_cost if job.status == LectureJobStatus.QUEUED else 0
    job.status = LectureJobStatus.CANCELLED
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
