"""Phần tính cho đồ thị hàm số và bảng biến thiên. Cả hai dùng chung kết quả của SymPy."""

from typing import Any

from app.media.figures.spec import FunctionGraph, VariationTable


def compute_graph(figure: FunctionGraph) -> dict[str, Any]:
    """Dãy điểm (ngắt nét ở chỗ không xác định), cực trị và tiệm cận."""
    raise NotImplementedError("PR-PIPE-11")


def compute_variation(figure: VariationTable) -> dict[str, Any]:
    """Nghiệm đạo hàm, dấu, giới hạn, chiều biến thiên. SymPy không giải được thì từ chối."""
    raise NotImplementedError("PR-PIPE-11")
