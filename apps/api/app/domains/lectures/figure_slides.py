"""Hình khoa học lúc soạn slide: phần thêm vào prompt và kiểm tra thông số AI điền (spec/04 mục 6).

Mô tả viết gọn bằng tay: đổ JSON schema của cả union vào prompt thì dài gấp nhiều lần.
"""

import json
from typing import Any

from pydantic import TypeAdapter, ValidationError

from app.media.figures import Figure, FigureKind
from app.media.figures.spec import load_molecules

_FIGURE = TypeAdapter(Figure)

# Loại hình → (các trường của figure, một ví dụ hợp lệ). Sửa figures/spec.py thì sửa cả ở đây.
FIGURE_GUIDE: dict[FigureKind, tuple[str, dict[str, Any]]] = {
    "function_graph": (
        "đồ thị hàm số. expression (biến x; + - * / ^, sqrt, abs, sin, cos, tan, ln, log, "
        "pi, e), x_min, x_max (khoảng vẽ)",
        {"kind": "function_graph", "expression": "x^3 - 3*x + 1", "x_min": -3, "x_max": 3},
    ),
    "variation_table": (
        "bảng biến thiên. expression (như function_graph)",
        {"kind": "variation_table", "expression": "(2*x+1)/(x-1)"},
    ),
    "geometry_2d": (
        "hình phẳng. points: 3 hoặc 4 đỉnh {name, x, y} theo thứ tự; constructions: "
        "{type: altitude|median|circumcircle|incircle, vertex (cho altitude, median)}",
        {
            "kind": "geometry_2d",
            "points": [
                {"name": "A", "x": 0, "y": 4},
                {"name": "B", "x": -2, "y": 0},
                {"name": "C", "x": 5, "y": 0},
            ],
            "constructions": [{"type": "altitude", "vertex": "A"}],
        },
    ),
    "solid_geometry": (
        "hình không gian. solid: triangular_pyramid|square_pyramid|triangular_prism|box|cone|"
        "cylinder|sphere; vertex_names (để trống là tên mặc định)",
        {"kind": "solid_geometry", "solid": "square_pyramid", "vertex_names": list("SABCD")},
    ),
    "data_chart": (
        "biểu đồ. chart_type: bar|line|pie; labels và values (cùng số phần tử, tối đa 12); "
        "x_label, y_label",
        {
            "kind": "data_chart",
            "chart_type": "bar",
            "labels": ["2023", "2024"],
            "values": [12.5, 15],
            "y_label": "Triệu tấn",
        },
    ),
    "force_diagram": (
        "phân tích lực. scene: flat_surface|inclined_plane|hanging_rope; angle_degrees (chỉ "
        "mặt nghiêng); mass_kg; friction: {static, kinetic} hoặc null",
        {
            "kind": "force_diagram",
            "scene": "inclined_plane",
            "angle_degrees": 30,
            "mass_kg": 4,
            "friction": {"static": 0.4, "kinetic": 0.3},
        },
    ),
    "lens_ray": (
        "ảnh qua thấu kính. lens: converging|diverging; focal_length, object_distance, "
        "object_height (cùng đơn vị, số dương)",
        {
            "kind": "lens_ray",
            "lens": "converging",
            "focal_length": 2,
            "object_distance": 3,
            "object_height": 1,
        },
    ),
    "circuit": (
        "mạch điện một vòng kín. loop: các phần tử nối tiếp, mỗi phần tử là {type: source|"
        "resistor|capacitor|lamp|switch|ammeter|voltmeter, label} hoặc {branches: [[phần tử], "
        "[phần tử]]} mắc song song; vôn kế phải nằm trong branches",
        {
            "kind": "circuit",
            "loop": [
                {"type": "source", "label": "12 V"},
                {
                    "branches": [
                        [{"type": "resistor", "label": "R1 = 10 Ω"}],
                        [{"type": "voltmeter"}],
                    ]
                },
            ],
        },
    ),
    "molecule": (
        "công thức cấu tạo. name: chỉ chọn trong danh sách",
        {"kind": "molecule", "name": "ethanol"},
    ),
    "periodic_table": (
        "bảng tuần hoàn. highlighted: ký hiệu các nguyên tố cần tô",
        {"kind": "periodic_table", "highlighted": ["Na", "Cl"]},
    ),
}


def figure_guide(kinds: list[FigureKind]) -> str:
    """Mỗi loại được phép một dòng mô tả và một ví dụ."""
    lines = []
    for kind in kinds:
        fields, example = FIGURE_GUIDE[kind]
        if kind == "molecule":
            names = dict.fromkeys(m["name"] for m in load_molecules().values())
            fields += f": {', '.join(names)}"
        lines.append(f"* {kind}: {fields}. Ví dụ: {json.dumps(example, ensure_ascii=False)}")
    return "\n".join(lines)


def figure_rule(kinds: list[FigureKind]) -> str:
    """Đoạn thêm vào prompt soạn chương. Gói không được vẽ loại nào thì không nhắc tới."""
    if not kinds:
        return ""
    return (
        "- Nội dung slide vẽ được từ thông số bằng một loại dưới đây thì thêm trường `figure` "
        "(đúng mẫu, không thêm trường khác, chỉ dùng số liệu trong tài liệu) và vẫn viết "
        "image_hint. Không dùng cho bố cục title, two_column; đã chọn material_image hoặc "
        "không có loại phù hợp thì figure=null.\n"
        f"{figure_guide(kinds)}\n"
    )


def parse_figure(raw: Any, kinds: list[FigureKind]) -> Figure:
    """Thông số hợp lệ và thuộc loại được phép, không thì ValueError kèm tên trường."""
    try:
        figure = _FIGURE.validate_python(raw)
    except ValidationError as error:
        raise ValueError(
            "; ".join(
                f"{'.'.join(map(str, e['loc'])) or 'figure'}: {e['msg']}" for e in error.errors()
            )
        ) from error
    if figure.kind not in kinds:
        raise ValueError(f"kind: môn này không vẽ loại {figure.kind}.")
    return figure
