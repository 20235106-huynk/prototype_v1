"""Mỗi loại lần chạy một file, mỗi file một hàm chính run_<kind>(ctx, job_id).

Quy tắc chung cho mọi lần chạy (spec/11, mục 4):
- Kết quả cũ chỉ bị thay khi cả lần chạy thành công.
- Lỗi thì đặt job failed, hoàn đúng phí của lần chạy, gửi sự kiện "failed".
- Xong thì đặt completed, gửi sự kiện "completed" lên kênh của bài giảng.
"""

# TODO(PR-FLOW-02): Hoàn phí bằng refund_failed_run (domains/lectures/runs.py). Bắt cả
# CancelledError khi quá giờ; worker tắt chủ động để ARQ chạy lại thì không hoàn.
