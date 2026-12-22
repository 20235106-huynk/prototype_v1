"""Đọc biểu thức hàm số AI hoặc giáo viên gửi lên."""

from typing import Any


def parse_expression(text: str) -> Any:
    """Đổi chuỗi thành biểu thức SymPy theo danh sách phép toán cho phép.

    Không dùng `eval` hay `sympify` trên chuỗi thô vì cả hai chạy được code lạ.
    """
    # TODO(PR-PIPE-11): Chặn cả lũy thừa quá lớn như 9**9**9.
    raise NotImplementedError("PR-PIPE-11")
