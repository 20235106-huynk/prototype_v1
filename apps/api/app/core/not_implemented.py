"""Câu trả lời chung cho các endpoint đã khai báo nhưng chưa làm xong."""

from typing import NoReturn

from fastapi import HTTPException, status


def not_implemented(card: str, feature: str) -> NoReturn:
    """Trả lỗi 501. `feature` là tên chức năng giáo viên hiểu được, `card` là mã thẻ."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=f"Chức năng {feature} đang được xây dựng, chưa dùng được ({card}).",
    )
