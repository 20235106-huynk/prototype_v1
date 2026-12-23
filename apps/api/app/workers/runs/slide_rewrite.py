"""Lần chạy `slide_rewrite`: AI soạn lại một slide."""

from typing import Any

from app.workers.common import lecture_run


@lecture_run
async def run_slide_rewrite(ctx: dict[str, Any], job_id: str) -> str:
    """Soạn lại đúng slide trong job.target_slide_ids.

    1. Đọc job, bài giảng và slide cần soạn.
    2. Đọc các mục sec_XX nguồn của slide, gọi composer soạn lại.
    3. Cất bản cũ vào deck_previous_json và thay đúng slide đó, giữ nguyên slide_id.
    """
    # TODO(PR-FLOW-05): Thêm hàm soạn một slide trong composer (dùng lại prompt soạn và kiểm tra).
    raise NotImplementedError("PR-FLOW-05")
