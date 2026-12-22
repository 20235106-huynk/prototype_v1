"""Giới hạn tần suất gọi API để chống spam và dò mật khẩu. Chưa gắn vào route nào."""

from collections.abc import Awaitable, Callable

from fastapi import Request


def rate_limit(
    scope: str, max_requests: int, window_seconds: int
) -> Callable[[Request], Awaitable[None]]:
    """Tạo dependency cho FastAPI: quá `max_requests` trong `window_seconds` giây thì chặn."""
    # TODO(PR-CORE-03): Đếm bằng INCR + EXPIRE trên Redis; không có Redis (test) thì đếm trong bộ
    # nhớ.
    # TODO(PR-CORE-03): Đã đăng nhập thì đếm theo user_id (nhiều giáo viên chung Wi-Fi), chưa thì
    # theo IP thật của client.
    # TODO(PR-CORE-03): Vượt ngưỡng trả 429 kèm header Retry-After và thông báo tiếng Việt.
    raise NotImplementedError("PR-CORE-03")
