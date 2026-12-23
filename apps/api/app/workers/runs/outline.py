"""Lần chạy `outline`: AI đề xuất dàn ý."""

from typing import Any

from app.workers.common import lecture_run


@lecture_run
async def run_outline(ctx: dict[str, Any], job_id: str) -> str:
    """Đề xuất dàn ý cho một bài giảng.

    1. Đọc job và bài giảng.
    2. Gọi LectureComposer.propose_outline, chuyển từng sự kiện lên kênh của bài.
    3. Ghi lectures.outline_json và outline_source_hash; bài đang draft chuyển sang outline_ready.
    """
    # TODO(PR-FLOW-03): Đề xuất lại bị lỗi thì dàn ý cũ còn nguyên; bài đã slides_ready giữ trạng
    # thái. Chỉ đếm hạn mức ngày DAILY_FREE_OUTLINE_RUNS khi chạy thành công.
    raise NotImplementedError("PR-FLOW-03")
