"""Phần tính cho hình phẳng, hình không gian và biểu đồ số liệu."""

from typing import Any

from app.media.figures.spec import DataChart, Geometry2D, SolidGeometry


def compute_geometry(figure: Geometry2D) -> dict[str, Any]:
    """Chân đường cao, trung điểm, tâm và bán kính đường tròn, vị trí nhãn ở phía ngoài hình."""
    raise NotImplementedError("PR-PIPE-12")


def compute_solid(figure: SolidGeometry) -> dict[str, Any]:
    """Vị trí đỉnh và nét khuất theo mẫu của từng khối."""
    raise NotImplementedError("PR-PIPE-12")


def compute_chart(figure: DataChart) -> dict[str, Any]:
    """Thang chia trục, tỷ lệ phần trăm."""
    raise NotImplementedError("PR-PIPE-12")
