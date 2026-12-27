"""Bộ đếm lượt miễn phí theo ngày lưu ở bảng users."""

from datetime import UTC, datetime, timedelta

from app.domains.credits.daily_quota import add_use, used_today


def test_counter_restarts_every_day():
    today = datetime.now(UTC).date()
    yesterday = today - timedelta(days=1)

    assert [used_today(3, day) for day in (today, yesterday, None)] == [3, 0, 0]
    assert add_use(3, today) == (4, today)
    assert add_use(3, yesterday) == add_use(0, None) == (1, today)
