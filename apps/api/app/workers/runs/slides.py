"""Lần chạy `slides`: soạn slide từ dàn ý đã duyệt."""

from typing import Any

from app.workers.common import lecture_run


@lecture_run
async def run_slides(ctx: dict[str, Any], job_id: str) -> str:
    """Soạn cả bộ slide.

    1. Đọc job, bài giảng và dàn ý (lectures.outline_json).
    2. Nếu job.run_input có `propose_outline=True` (Tạo nhanh) thì tự đề xuất dàn ý trước và lưu
       vào outline_json + outline_source_hash trên cùng lần chạy này; lỗi chặng nào cũng hoàn đủ
       COST_SLIDE_GENERATION.
    3. Gọi LectureComposer.write_slides, chuyển từng sự kiện lên kênh của bài.
    4. Gắn hình có sẵn. Chỗ thiếu giữ image_prompt, image_hint; không vẽ hình AI.
    5. Cất slide cũ vào deck_previous_json và ghi deck_json + slides_source_hash cùng giao dịch.
    6. Bài chuyển sang slides_ready.
    """
    # TODO(PR-CORE-04): Lưu bản nháp vào deck_snapshot ngay khi soạn xong chữ; chạy lại thì khỏi
    # gọi LLM.
    # TODO(PR-PIPE-14): Slide có figure thì gọi render_figure, lưu image_key và image_source =
    # "drawn". FigureError thì bỏ figure, để khung chờ hình; lần chạy vẫn thành công.
    # TODO(PR-LIB-04): Slide chưa có hình tài liệu thì tìm find_matching_element trong kho, lưu
    # visual_element_id; báo số hình lấy từ kho và số khung chờ vào agent_trace, SSE.
    # TODO(PR-FLOW-11): Khóa dòng job và kiểm tra chưa cancelled trước khi ghi kết quả.
    raise NotImplementedError("PR-FLOW-04")
