"""Lần chạy `narration`: viết lời đọc cho video."""

from typing import Any

from app.workers.common import lecture_run


@lecture_run
async def run_narration(ctx: dict[str, Any], job_id: str) -> str:
    """Viết lời đọc cho slide còn thiếu hoặc đã cũ.

    1. Đọc job, bài giảng; chọn slide cần viết.
    2. Gọi LectureComposer.write_narration cho từng slide.
    3. Chỉ ghi narration_script và narration_source_hash, không sửa trường nào khác.
    """
    # TODO(PR-FLOW-06): Lời giáo viên đã sửa tay chỉ bị thay khi slide_id nằm trong
    # job.run_input (overwrite_slide_ids).
    raise NotImplementedError("PR-FLOW-06")
