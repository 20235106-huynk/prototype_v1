"""Suy ra thời lượng và khoảng trang từ một bài trong chương trình.

Web không tự tính lại: các số này được trả kèm từng bài ở GET /curricula/{id}.
"""

import re

MINUTES_PER_PERIOD = 45
# "84", "84-88", "tr. 84–88". Dạng khác (nhiều đoạn, chữ số La Mã) thì không đoán.
PAGE_LABEL = re.compile(
    r"\s*(?:(?:trang|tr|pp|p)\.?\s*)?(\d+)(?:\s*[-–—]\s*(\d+))?\s*", re.IGNORECASE
)


def minutes_for(periods: int | None) -> int | None:
    """Số phút của bài, nằm trong giới hạn thời lượng của bài giảng."""
    return min(240, max(5, periods * MINUTES_PER_PERIOD)) if periods else None


def pages_from_label(label: str | None) -> tuple[int, int] | None:
    """Trang đầu và trang cuối đọc từ cột trang nguồn. Chưa so với số trang của tài liệu."""
    match = PAGE_LABEL.fullmatch(label or "")
    if match is None:
        return None
    start = int(match[1])
    end = int(match[2] or start)
    return (start, end) if 1 <= start <= end else None
