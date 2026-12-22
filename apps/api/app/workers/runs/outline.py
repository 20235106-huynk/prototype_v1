"""Lần chạy `outline`: AI đề xuất dàn ý."""

from typing import Any


async def run_outline(ctx: dict[str, Any], job_id: str) -> str:
    """Đề xuất dàn ý cho một bài giảng.

    1. Đọc job và bài giảng.
    2. Gọi LectureComposer.propose_outline, chuyển từng sự kiện lên kênh của bài.
    3. Ghi lectures.outline_json; bài đang draft chuyển sang outline_ready.
    4. Nếu là "Tạo nhanh" (cờ trong job.run_input) thì mở tiếp lần chạy slides.
    """
    # TODO(PR-FLOW-03): Đề xuất lại bị lỗi thì dàn ý cũ còn nguyên; bài đã slides_ready giữ trạng
    # thái.
    # TODO(PR-FLOW-04): Nối "Tạo nhanh" sang lần chạy slides.
    raise NotImplementedError("PR-FLOW-03")
