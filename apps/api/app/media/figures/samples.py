"""Hình mẫu của mọi loại đã có mẫu TikZ, dùng cho test và nạp bộ nhớ đệm của Tectonic.

`python -m app.media.figures.samples [thư mục]` vẽ hết (được tải gói LaTeX còn thiếu); có
thư mục thì lưu PNG vào đó. Thêm loại hình mới thì thêm đủ biến thể vào SAMPLES.
"""

import asyncio
import sys
from pathlib import Path

from app.media.figures.renderer import render_figure
from app.media.figures.spec import (
    DataChart,
    Figure,
    FunctionGraph,
    Geometry2D,
    SolidGeometry,
    VariationTable,
)


def _graph(expression: str, x_min: float = -5, x_max: float = 5) -> FunctionGraph:
    return FunctionGraph(kind="function_graph", expression=expression, x_min=x_min, x_max=x_max)


def _table(expression: str) -> VariationTable:
    return VariationTable(kind="variation_table", expression=expression)


def _plane(corners: str, *constructions: str) -> Geometry2D:
    """corners: "A 0 0, B 4 0, ..."; constructions: "altitude A", "incircle"."""
    points = [corner.split() for corner in corners.split(",")]
    items = [(text.split() + [None])[:2] for text in constructions]
    return Geometry2D(
        kind="geometry_2d",
        points=[{"name": n, "x": x, "y": y} for n, x, y in points],
        constructions=[{"type": t, "vertex": v} for t, v in items],
    )


def _solid(solid: str) -> SolidGeometry:
    return SolidGeometry(kind="solid_geometry", solid=solid)


def _chart(chart_type: str, labels: list[str], values: list[float], x="", y="") -> DataChart:
    return DataChart(
        kind="data_chart",
        chart_type=chart_type,
        labels=labels,
        values=values,
        x_label=x,
        y_label=y,
    )


_ACUTE = "A 1 4, B 0 0, C 5 0"
_RIGHT = "A 0 0, B 4 0, C 0 3"
_OBTUSE = "A -2 3, B 0 0, C 5 0"
_EVERYTHING = [f"{kind} {v}" for kind in ("altitude", "median") for v in "ABC"]
_MONTHS = [f"Tháng {i}" for i in range(1, 13)]
_LONG = "Tỷ lệ học sinh giỏi & khá của trường THPT (100%) lớp 10A_1"
_SUBJECTS = ["Toán", "Ngữ văn", "Tiếng Anh", "Vật lí", "Hóa học", "Sinh học", "Sử", "Địa"]

SAMPLES: dict[str, Figure] = {
    "graph_cubic": _graph("x^3 - 3x + 1", -3, 3),
    "graph_reciprocal": _graph("1/x"),
    "graph_oblique": _graph("(x^2+1)/(x-1)", -4, 6),
    "graph_rational": _graph("(2x+1)/(x-1)", -4, 6),
    "graph_sqrt": _graph("sqrt(x)", 0, 9),
    "graph_sin": _graph("sin(x)", -6.5, 6.5),
    "graph_abs": _graph("abs(x)", -4, 4),
    "graph_exp": _graph("e^x", -3, 3),
    "graph_ln": _graph("ln(x)", -1, 8),
    "graph_quartic": _graph("x^4 - 2x^2", -2, 2),
    "graph_square": _graph("x^2", -3, 3),
    "graph_hole": _graph("(x^2-1)/(x-1)", -3, 4),
    "graph_huge": _graph("10^6 x^2", -10, 10),
    "graph_tiny": _graph("x^2/10^6", -5, 5),
    "graph_far_from_origin": _graph("x + 100", 50, 60),
    "table_cubic": _table("x^3 - 3x + 1"),
    "table_reciprocal": _table("1/x"),
    "table_oblique": _table("(x^2+1)/(x-1)"),
    "table_rational": _table("(2x+1)/(x-1)"),
    "table_sqrt": _table("sqrt(x)"),
    "table_two_domains": _table("sqrt(x^2-1)"),
    "table_two_domains_open": _table("ln(x^2-1)"),
    "table_half_circle": _table("sqrt(4-x^2)"),
    "table_abs": _table("abs(x^2-1)"),
    "table_exp": _table("e^x"),
    "table_exp_base_2": _table("2^x"),
    "table_ln": _table("ln(x)"),
    "table_quartic": _table("x^4 - 2x^2"),
    "table_square": _table("x^2"),
    "table_inflection": _table("x^3"),
    "table_two_inflections": _table("3x^5 - 5x^3"),
    "table_surds": _table("x^3 - 6x"),
    "table_fractions": _table("x/(x^2+1)"),
    "plane_acute": _plane(_ACUTE, "altitude A", "circumcircle"),
    "plane_right": _plane(_RIGHT, "altitude A", "median A", "circumcircle"),
    "plane_obtuse": _plane(_OBTUSE, "altitude A", "altitude C"),
    "plane_three_altitudes": _plane(_ACUTE, "altitude A", "altitude B", "altitude C"),
    "plane_three_medians": _plane(_ACUTE, "median A", "median B", "median C"),
    "plane_everything": _plane(_ACUTE, *_EVERYTHING[:4], "circumcircle", "incircle"),
    "plane_six_lines": _plane(_OBTUSE, *_EVERYTHING),
    "plane_tangential": _plane("A 0 0, B 8 0, C 6 5.6569, D 2 5.6569", "incircle"),
    "plane_cyclic": _plane("A 0 0, B 6 0, C 5 3, D 1 3", "circumcircle"),
    "plane_huge": _plane("A -10000 -10000, B 10000 -10000, C 0 9000", "incircle"),
    "plane_tiny": _plane("M' 0 0, N1 0.000003 0, P 0 0.000004", "altitude M'", "incircle"),
    "solid_triangular_pyramid": _solid("triangular_pyramid"),
    "solid_square_pyramid": _solid("square_pyramid"),
    "solid_triangular_prism": _solid("triangular_prism"),
    "solid_box": _solid("box"),
    "solid_cone": _solid("cone"),
    "solid_cylinder": _solid("cylinder"),
    "solid_sphere": _solid("sphere"),
    "chart_bar_one": _chart("bar", ["Lớp 10A"], [42], "Lớp", "Số học sinh"),
    "chart_bar_months": _chart(
        "bar",
        _MONTHS,
        [12, -3.5, 8, 15, -7, 0, 22, 18, 9, -1, 4, 11],
        "Tháng",
        "Lợi nhuận (tỷ đồng)",
    ),
    "chart_bar_long_labels": _chart("bar", [_LONG] * 12, [10 * i for i in range(1, 13)], y="%"),
    "chart_bar_large_values": _chart("bar", _MONTHS, [-(10**12), 10**12] * 6),
    "chart_bar_wrapped": _chart(
        "bar", ["Nông nghiệp và thủy sản", "Công nghiệp", "Dịch vụ"], [11.9, 37.1, 42.5]
    ),
    "chart_line": _chart(
        "line", _MONTHS[:7], [18, 21.5, 19, 26, 31, 30.5, 24], "Thời gian", "Nhiệt độ (°C)"
    ),
    "chart_line_tiny": _chart("line", ["a", "b", "c"], [0.00001, -0.00002, 0.00003]),
    "chart_pie_two": _chart("pie", ["Nam", "Nữ"], [55, 45], "Giới tính"),
    "chart_pie_small_slices": _chart(
        "pie", [*_SUBJECTS[:6], _LONG, "C_%&#"], [40, 30, 2, 1, 1, 0.5, 25, 0.01]
    ),
    "chart_pie_many": _chart("pie", [*_SUBJECTS, "GDCD", "Tin", "Nhạc", "Họa"], [1] * 12),
    "chart_pie_whole": _chart("pie", ["Đạt", "Chưa đạt"], [1, 0]),
}


async def _draw_all(folder: Path | None) -> None:
    for name, figure in SAMPLES.items():
        png = await render_figure(figure, only_cached=False)
        if folder:
            (folder / f"{name}.png").write_bytes(png)
        print(name)


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if target:
        target.mkdir(parents=True, exist_ok=True)
    asyncio.run(_draw_all(target))
