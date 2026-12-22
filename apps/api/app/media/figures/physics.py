"""Phần tính cho sơ đồ lực, thấu kính và mạch điện."""

from typing import Any

from app.media.figures.spec import Circuit, ForceDiagram, LensRay


def compute_forces(figure: ForceDiagram) -> dict[str, Any]:
    """Hướng và độ dài các lực, vật trượt hay đứng yên."""
    raise NotImplementedError("PR-PIPE-13")


def compute_lens_image(figure: LensRay) -> dict[str, Any]:
    """Vị trí, chiều và độ lớn của ảnh. Vật ở đúng tiêu điểm thì tia ló song song."""
    raise NotImplementedError("PR-PIPE-13")


def layout_circuit(figure: Circuit) -> dict[str, Any]:
    """Vị trí linh kiện và dây nối."""
    raise NotImplementedError("PR-PIPE-13")
