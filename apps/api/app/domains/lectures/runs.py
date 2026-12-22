"""Mở, dừng và hoàn tiền cho một lần chạy AI của bài giảng.

Mọi lần trừ credit cho bài giảng đều đi qua `start_run`. Chưa route nào gọi.
Tên job trong hàng đợi là `run_<kind>` (xem app/workers/runs/).
"""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.lectures.models import LectureJob, LectureJobStatus, RunKind

# Lần chạy ở ba trạng thái này đã kết thúc; còn lại là đang hoạt động.
FINISHED_STATUSES = frozenset(
    {LectureJobStatus.COMPLETED, LectureJobStatus.FAILED, LectureJobStatus.CANCELLED}
)


async def start_run(db: AsyncSession, *, lecture_id: UUID, kind: RunKind, cost: int) -> LectureJob:
    """Tạo lần chạy, trừ credit rồi đưa vào hàng đợi. Trả về lần chạy vừa tạo."""
    # TODO(PR-FLOW-02): Kiểm tra trạng thái bài, tạo job và trừ credit trong một giao dịch, commit
    # rồi mới đưa vào hàng đợi. Đang có job khác thì 409, thiếu credit thì 402 và không tạo job.
    # TODO(PR-FLOW-02): Đưa vào hàng đợi lỗi thì đặt job failed và hoàn tiền ngay.
    # TODO(PR-CORE-05): Gọi enqueue_job với _job_id=f"run:{job.id}" để tra được job đang chạy.
    raise NotImplementedError("PR-FLOW-02")


async def cancel_run(db: AsyncSession, *, lecture_id: UUID, job_id: UUID) -> LectureJob:
    """Dừng một lần chạy. Gọi lại lần hai không đổi gì."""
    # TODO(PR-FLOW-11): Khóa dòng job rồi đặt cancelled. Còn trong hàng đợi thì hoàn đủ,
    # đã bắt đầu thì không hoàn.
    raise NotImplementedError("PR-FLOW-11")


async def refund_failed_run(db: AsyncSession, *, job: LectureJob, reason: str) -> None:
    """Hoàn đúng phí của lần chạy bị lỗi, tối đa một lần."""
    # TODO(PR-CORE-05): Worker và reap_stale_jobs cùng gọi hàm này, nên phải dùng khóa
    # job_fail_refund:{job.id} (PR-CORE-02) để không hoàn hai lần.
    raise NotImplementedError("PR-CORE-05")
