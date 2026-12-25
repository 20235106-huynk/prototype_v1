"""Bộ đếm lượt miễn phí trong ngày lưu ở bảng users: một cột số lượt và một cột ngày UTC.

Dùng cho nghe thử và tách bảng chương trình. Dàn ý và lời đọc thì đếm theo lần chạy, xem
free_runs_left trong lectures/pricing.py.
"""

from datetime import UTC, date, datetime


def used_today(count: int, counted_on: date | None) -> int:
    """Số lượt đã dùng hôm nay. Bộ đếm của ngày khác thì coi như chưa dùng lượt nào."""
    return count if counted_on == datetime.now(UTC).date() else 0


def add_use(count: int, counted_on: date | None) -> tuple[int, date]:
    """Tính thêm một lượt, sang ngày mới thì đếm lại từ đầu. Gọi khi đang khóa dòng user."""
    today = datetime.now(UTC).date()
    return (count + 1 if counted_on == today else 1), today
