"""Hình mẫu của mọi loại đã có mẫu TikZ, dùng cho test và nạp bộ nhớ đệm của Tectonic.

`python -m app.media.figures.samples [thư mục]` vẽ hết (được tải gói LaTeX còn thiếu); có
thư mục thì lưu PNG vào đó. Thêm loại hình mới thì thêm đủ biến thể vào SAMPLES.
"""

import asyncio
import sys
from pathlib import Path

from app.media.figures.renderer import render_figure
from app.media.figures.spec import Figure, FunctionGraph, VariationTable


def _graph(expression: str, x_min: float = -5, x_max: float = 5) -> FunctionGraph:
    return FunctionGraph(kind="function_graph", expression=expression, x_min=x_min, x_max=x_max)


def _table(expression: str) -> VariationTable:
    return VariationTable(kind="variation_table", expression=expression)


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
