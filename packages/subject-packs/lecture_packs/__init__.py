"""Các gói môn cắm vào core. Thêm môn: tạo thư mục của môn rồi thêm vào MODULES."""

from app.ports import SubjectModule
from lecture_packs.literature import MODULE as LITERATURE_MODULE
from lecture_packs.math import MODULE as MATH_MODULE

MODULES: tuple[SubjectModule, ...] = (MATH_MODULE, LITERATURE_MODULE)
