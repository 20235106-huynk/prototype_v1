"""Dữ liệu cho mẫu công thức cấu tạo và bảng tuần hoàn."""

import re
from typing import Any

from app.media.figures.renderer import Tex, escape_latex
from app.media.figures.spec import Molecule, PeriodicTable, load_elements, load_molecules

_FORMULA = re.compile(r"(?:[A-Z][a-z]?\d*)+")
_CELL_WIDTH, _CELL_HEIGHT = 1.3, 1.45  # cm


def _subscripts(formula: str) -> Tex:
    return Tex(re.sub(r"\d+", r"\\textsubscript{\g<0>}", escape_latex(formula)))


def molecule_entry(entry: dict[str, Any], name: str) -> dict[str, Any]:
    """Tên giáo viên dùng nằm dưới hình; tên là công thức thì cũng viết chỉ số dưới."""
    title: str = name
    if _FORMULA.fullmatch(name):
        title = _subscripts(name)
    formula = _subscripts(entry["formula"])
    # chemfig lấy từ molecules.json của dự án nên được chèn nguyên.
    return {
        "chemfig": Tex(entry["chemfig"]),
        "title": title,
        "formula": "" if name == entry["formula"] else formula,
    }


def molecule_context(figure: Molecule) -> dict[str, Any]:
    entry = load_molecules()[figure.name.casefold()]
    return {"molecules": [molecule_entry(entry, figure.name)]}


def _position(element: dict[str, Any]) -> tuple[float, float]:
    """(cột, hàng). Ce–Lu và Th–Lr không thuộc nhóm nào: xếp thành hai hàng bên dưới."""
    if element["group"]:
        return element["group"], element["period"]
    first = 58 if element["period"] == 6 else 90
    return 4 + element["z"] - first, element["period"] + 2.4


def periodic_context(figure: PeriodicTable) -> dict[str, Any]:
    data = load_elements()
    chosen = set(figure.highlighted)

    def place(column: float, row: float) -> tuple[float, float]:
        return (column - 1) * _CELL_WIDTH, -(row - 1) * _CELL_HEIGHT

    cells = []
    for element in data["elements"]:
        x, y = place(*_position(element))
        cells.append(
            {
                "x": x,
                "y": y,
                "z": element["z"],
                "symbol": element["symbol"],
                "mass": element["mass"],
                "color": Tex(element["category"].replace("_", "")),
                "highlighted": element["symbol"] in chosen,
                "faded": bool(chosen) and element["symbol"] not in chosen,
            }
        )
    # Ô được tô vẽ sau cùng để viền không bị ô bên cạnh che.
    cells.sort(key=lambda cell: cell["highlighted"])
    # Chú giải nằm trong khoảng trống phía trên các kim loại chuyển tiếp, ba cột.
    legend = [
        {
            "x": (2.3 + 3.4 * (i // 4)) * _CELL_WIDTH,
            "y": -(0.1 + 0.5 * (i % 4)) * _CELL_HEIGHT,
            "color": Tex(code.replace("_", "")),
            "name": name,
        }
        for i, (code, name) in enumerate(data["categories"].items())
    ]
    groups = []
    for number, group in data["groups"].items():
        # Nhãn nhóm nằm ngay trên ô cao nhất của cột.
        top = min(e["period"] for e in data["elements"] if e["group"] == int(number))
        x, y = place(int(number), top)
        groups.append(
            {"x": x + _CELL_WIDTH / 2, "y": y, "number": int(number), "label": group["label"]}
        )
    return {
        "width": _CELL_WIDTH,
        "height": _CELL_HEIGHT,
        "cells": cells,
        "legend": legend,
        "groups": groups,
        "periods": [{"number": n, "y": place(1, n)[1] - _CELL_HEIGHT / 2} for n in range(1, 8)],
        "series": [
            {"name": "Họ lanthanide", "y": place(1, 8.4)[1] - _CELL_HEIGHT / 2},
            {"name": "Họ actinide", "y": place(1, 9.4)[1] - _CELL_HEIGHT / 2},
        ],
        "series_x": 3 * _CELL_WIDTH - 0.15,
    }
