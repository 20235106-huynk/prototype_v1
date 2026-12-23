"""Mỗi loại lần chạy một file, mỗi file một hàm chính run_<kind>(ctx, job_id) gắn @lecture_run.

Quy tắc chung cho mọi lần chạy (spec/11, mục 4):
- Kết quả cũ chỉ bị thay khi cả lần chạy thành công.
- Lỗi thì cứ để exception bay ra: @lecture_run (workers/common.py) đặt job failed, hoàn đúng phí
  của lần chạy và gửi sự kiện "failed".
- Xong thì đặt completed, gửi sự kiện "completed" lên kênh của bài giảng.
"""
