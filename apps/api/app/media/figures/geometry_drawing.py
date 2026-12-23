"""Đổi số liệu của geometry.py thành dữ liệu cho mẫu: tọa độ cm, chỗ đặt nhãn, chia dòng chữ."""

import math
import re
import textwrap
from typing import Any

from app.media.figures.drawing import Point, _Labels
from app.media.figures.expression import format_number
from app.media.figures.geometry import compute_chart, compute_geometry, compute_solid
from app.media.figures.renderer import FigureError, Tex, escape_latex
from app.media.figures.spec import DataChart, Geometry2D, SolidGeometry

_WIDTH, _HEIGHT = 10.0, 8.0  # cm, khung của hình phẳng và hình không gian
_MIN_SIDE = 1.2  # cm; cạnh ngắn hơn thì tên điểm và các đường dựng dính vào nhau
_RIGHT_ANGLE = 0.26  # cạnh ô vuông đánh dấu góc vuông, cố định bất kể tỉ lệ hình
_NAME = re.compile(r"([A-Za-z]+?)_?(\d*)(['’′]*)")


def _fit(xs: list[float], ys: list[float], width: float, height: float) -> tuple[float, Any]:
    """Tỉ lệ (chung cho hai trục) và hàm đổi một điểm về cm, gốc ở góc dưới trái."""
    x_low, y_low = min(xs), min(ys)
    scale = min(width / (max(xs) - x_low or 1e-300), height / (max(ys) - y_low or 1e-300))

    def place(x: float, y: float) -> Point:
        return ((x - x_low) * scale, (y - y_low) * scale)

    return scale, place


def _ellipse(
    center: Point, rx: float, ry: float, start: float = 0, end: float = 360
) -> list[Point]:
    steps = max(2, int(abs(end - start) / 4))
    angles = [math.radians(start + (end - start) * i / steps) for i in range(steps + 1)]
    return [(center[0] + rx * math.cos(a), center[1] + ry * math.sin(a)) for a in angles]


def _name_points(labels: _Labels, points: list[dict], places: dict[str, Point]) -> None:
    """Đặt tên điểm: ưu tiên hướng ra ngoài hình, hết chỗ mới xoay dần vào trong."""
    for item in points:
        name = item["name"]
        if name.startswith("_"):
            continue
        match = _NAME.fullmatch(name)
        if match:
            letters, digits, primes = match.groups()
            code = letters + (f"_{{{digits}}}" if digits else "") + "'" * len(primes)
            chars = len(letters) + 0.6 * (len(digits) + len(primes))
        else:
            code, chars = rf"\text{{{escape_latex(name)}}}", len(name)
        width, height = 0.24 * chars + 0.06, 0.36
        x, y = places[name]
        spots = []
        for turns in ((0, 25, -25, 50, -50, 75, -75, 100, -100), (135, -135, 180)):
            for gap in (0.1, 0.25, 0.45, 0.7):
                for turn in turns:
                    angle = math.radians(item["angle"] + turn)
                    spots.append(
                        (
                            x + (gap + width / 2) * math.cos(angle),
                            y + (gap + height / 2) * math.sin(angle),
                        )
                    )
        labels.add(code, spots, size=(width, height))


def _corner(foot: Point, side: Point, apex: Point) -> list[Point]:
    def unit(target: Point) -> Point:
        length = math.dist(foot, target) or 1
        return (
            (target[0] - foot[0]) / length * _RIGHT_ANGLE,
            (target[1] - foot[1]) / length * _RIGHT_ANGLE,
        )

    u, v = unit(side), unit(apex)
    return [
        (foot[0] + u[0], foot[1] + u[1]),
        (foot[0] + u[0] + v[0], foot[1] + u[1] + v[1]),
        (foot[0] + v[0], foot[1] + v[1]),
    ]


def plane_context(figure: Geometry2D) -> dict[str, Any]:
    # Đổi về cỡ vài cm trước khi tính: thông số có thể rất nhỏ hoặc rất lớn, mà sai số cho phép
    # trong compute_geometry và giới hạn số của TeX đều là giá trị tuyệt đối.
    _, shrink = _fit([p.x for p in figure.points], [p.y for p in figure.points], _WIDTH, _HEIGHT)
    moved = [
        p.model_copy(update=dict(zip(("x", "y"), shrink(p.x, p.y), strict=True)))
        for p in figure.points
    ]
    data = compute_geometry(figure.model_copy(update={"points": moved}))
    x_low, y_low, x_high, y_high = data["bbox"]
    scale, place = _fit([x_low, x_high], [y_low, y_high], _WIDTH, _HEIGHT)
    places = {p["name"]: place(p["x"], p["y"]) for p in data["points"]}
    corners_at = [places[p.name] for p in figure.points]
    if min(map(math.dist, corners_at, corners_at[1:] + corners_at[:1])) < _MIN_SIDE:
        raise FigureError("Hình quá dẹt nên vẽ ra không đọc được, hãy chỉnh lại tọa độ các đỉnh.")

    segments = [
        {"a": places[s["from"]], "b": places[s["to"]], "style": s["style"]}
        for s in data["segments"]
    ]
    circles = [
        {"center": places[c["center"]], "radius": c["radius"] * scale} for c in data["circles"]
    ]
    corners = [_corner(places[f], places[s], places[a]) for s, f, a in data["right_angles"]]
    # Chấm ở tâm và các điểm dựng thêm; đỉnh đã là chỗ hai cạnh gặp nhau.
    vertices = {p.name for p in figure.points}
    centers = {c["center"] for c in data["circles"]}
    dots = [at for name, at in places.items() if name not in vertices or name in centers]

    paths = [[s["a"], s["b"]] for s in segments] + corners
    paths += [_ellipse(c["center"], c["radius"], c["radius"]) for c in circles]
    paths += [[(x - 0.05, y), (x + 0.05, y)] for x, y in dots]
    labels = _Labels(paths)
    _name_points(labels, data["points"], places)
    return {
        "segments": segments,
        "circles": circles,
        "corners": corners,
        "dots": dots,
        "labels": labels.items,
    }


def solid_context(figure: SolidGeometry) -> dict[str, Any]:
    data = compute_solid(figure)
    xs = [p["x"] for p in data["points"]]
    ys = [p["y"] for p in data["points"]]
    for arc in data["arcs"]:
        xs += [arc["cx"] - arc["rx"], arc["cx"] + arc["rx"]]
        ys += [arc["cy"] - arc["ry"], arc["cy"] + arc["ry"]]
    scale, place = _fit(xs, ys, _WIDTH, _HEIGHT)
    places = {p["name"]: place(p["x"], p["y"]) for p in data["points"]}

    edges = [
        {"a": places[e["from"]], "b": places[e["to"]], "hidden": e["hidden"]} for e in data["edges"]
    ]
    arcs = []
    paths = [[e["a"], e["b"]] for e in edges]
    for arc in data["arcs"]:
        center = place(arc["cx"], arc["cy"])
        rx, ry = arc["rx"] * scale, arc["ry"] * scale
        path = _ellipse(center, rx, ry, arc["start"], arc["end"])
        paths.append(path)
        arcs.append({**arc, "from": path[0], "rx": rx, "ry": ry})
    # Khối tròn chỉ có tên tâm và đỉnh nón: chấm lại cho rõ vị trí.
    round_solid = bool(arcs)
    dots = [at for name, at in places.items() if round_solid and not name.startswith("_")]
    paths += [[(x - 0.05, y), (x + 0.05, y)] for x, y in dots]
    labels = _Labels(paths)
    _name_points(labels, data["points"], places)
    # Nét khuất vẽ trước để nét liền đè lên chỗ giao nhau.
    edges.sort(key=lambda e: not e["hidden"])
    return {"edges": edges, "arcs": arcs, "dots": dots, "labels": labels.items}


# --- Biểu đồ --------------------------------------------------------------------------------------

_CHART_HEIGHT = 7.0
_CHAR = 0.17  # bề rộng ước lượng của một chữ 10pt thu 0,85 (cm)
# Đậm nhạt xen kẽ để hai lát cạnh nhau vẫn khác nhau khi in đen trắng.
_PALETTE = (
    "1D4ED8", "FBBF24", "047857", "FBCFE8", "7F1D1D", "7DD3FC",
    "6D28D9", "BEF264", "374151", "FDBA74", "0E7490", "E5E7EB",
)  # fmt: skip


def _lines(text: str, width: int, newline: str = r"\\{}") -> Tex:
    """Tự chia dòng (cắt cả từ quá dài) để chữ không tràn sang nhãn bên cạnh."""
    return Tex(newline.join(map(escape_latex, textwrap.wrap(text, width) or [""])))


def _line_length(text: str, room: float) -> int:
    """Số chữ vừa một dòng rộng `room` cm. Chữ hoa rộng hơn chữ thường nhiều."""
    mostly_upper = sum(c.isupper() for c in text) > len(text) / 2
    return max(1, int(room / (_CHAR * 1.8 if mostly_upper else _CHAR)))


def _value_text(value: float, text: str) -> str:
    """compute_chart giữ 4 chữ số thập phân, số khác 0 mà nhỏ hơn nữa sẽ thành "0"."""
    if text == "0" and value:
        text = format_number(value, 1 - math.floor(math.log10(abs(value))))
    return text


def _math(text: str) -> Tex:
    """Số viết trong công thức để dấu trừ không thành gạch nối."""
    return Tex(f"${escape_latex(text).replace(',', '{,}')}$")


def chart_context(figure: DataChart) -> dict[str, Any]:
    data = compute_chart(figure)
    return _pie(data) if figure.chart_type == "pie" else _axes_chart(data)


def _axes_chart(data: dict[str, Any]) -> dict[str, Any]:
    items = data["items"]
    slot = max(1.25, 10 / len(items))
    width = slot * len(items)
    low, high = data["y_min"], data["y_max"]

    def py(value: float) -> float:
        return (value - low) / (high - low) * _CHART_HEIGHT

    points = [(slot * (i + 0.5), py(item["value"])) for i, item in enumerate(items)]
    texts = [_value_text(item["value"], item["text"]) for item in items]
    # Số dài hơn bề ngang một cột thì dựng đứng.
    upright = max(map(len, texts)) * 0.19 > slot - 0.1
    bar = data["chart_type"] == "bar"
    values: list[dict[str, Any]] = []
    labels = _Labels([] if bar else [points])
    for item, (x, y), text in zip(items, points, texts, strict=True):
        below = item["value"] < 0
        sign = -1 if below else 1
        if upright:
            anchor = "east" if below else "west"
            values.append({"x": x, "y": y + sign * 0.12, "anchor": anchor, "text": _math(text)})
            continue
        # Cột: số nằm ngay đầu cột. Đường: tránh cả đoạn thẳng đi qua.
        spots = [(x, y + sign * 0.3)]
        if not bar:
            spots += [(x, y - sign * 0.3), (x - 0.4, y + 0.25), (x + 0.4, y + 0.25)]
            spots += [(x - 0.4, y - 0.25), (x + 0.4, y - 0.25), (x, y + sign * 0.65)]
        labels.add(text.replace(",", "{,}"), spots)

    # Nhãn trục hoành nằm dưới cả số của cột âm thấp nhất.
    hang = max((len(t) * 0.19 if upright else 0.45) - py(i["value"]) + 0.1
               for i, t in zip(items, texts, strict=True) if i["value"] < 0) \
        if low < 0 else 0  # fmt: skip
    lengths = [_line_length(i["label"], slot - 0.15) for i in items]
    wraps = [
        textwrap.wrap(i["label"], n, break_long_words=False)
        for i, n in zip(items, lengths, strict=True)
    ]
    flat = all(
        len(w) <= 3 and all(len(line) <= n for line in w)
        for w, n in zip(wraps, lengths, strict=True)
    )
    return {
        "pie": False,
        "bar": bar,
        "width": width,
        "height": _CHART_HEIGHT,
        "half_bar": slot * 0.3,
        "zero": py(0),
        "ticks": [{"y": py(t["value"]), "text": _math(t["text"])} for t in data["ticks"]],
        "points": points,
        "values": values,
        "labels": labels.items,
        "categories": [
            {"x": x, "text": _lines(item["label"], n if flat else 30)}
            for item, (x, _), n in zip(items, points, lengths, strict=True)
        ],
        "rotated": not flat,
        "category_y": -0.15 - max(0, hang),
        "x_label": _lines(data["x_label"], 60) if data["x_label"] else "",
        "y_label": _lines(data["y_label"], 40) if data["y_label"] else "",
    }


# --- Biểu đồ quạt ---------------------------------------------------------------------------------

_RADIUS = 3.2
_NODE_SCALE = 0.85  # data_chart.tex thu nhỏ mọi node, kể cả bề rộng cột bên trong
_LEGEND = 5.6  # cm, bề rộng tối đa của tên trong chú giải
_SMALL_SLICE = 7.0  # phần trăm; lát hẹp hơn không đủ chỗ cho chữ bên trong


def _dark(color: str) -> bool:
    r, g, b = (int(color[i : i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b < 140


def _spread(heights: list[float], gap: float) -> list[float]:
    """Đẩy các nhãn (xếp từ trên xuống) ra cho cách nhau ít nhất `gap`, giữ quanh chỗ cũ."""
    groups: list[list[float]] = []  # mỗi cụm: [tổng tâm mong muốn, số nhãn]
    for index, height in enumerate(heights):
        groups.append([height + index * gap, 1])
        while len(groups) > 1 and groups[-2][0] / groups[-2][1] <= groups[-1][0] / groups[-1][1]:
            total, count = groups.pop()
            groups[-1][0] += total
            groups[-1][1] += count
    flat = [total / count for total, count in groups for _ in range(int(count))]
    return [value - index * gap for index, value in enumerate(flat)]


def _pie(data: dict[str, Any]) -> dict[str, Any]:
    slices, inside, outside = [], [], []
    for index, item in enumerate(data["slices"]):
        color = _PALETTE[index]
        text = "<0,1%" if item["value"] and not item["percent"] else item["text"]
        code = Tex(escape_latex(text))
        sweep = item["start"] - item["end"]
        slices.append(
            {
                "color": color,
                "start": item["start"],
                "end": item["end"],
                "full": sweep > 359.9,
                "empty": sweep == 0,
                "legend": _lines(
                    item["label"], _line_length(item["label"], _LEGEND), r"\newline{}"
                ),
                "percent": code,
            }
        )
        middle = math.radians((item["start"] + item["end"]) / 2)
        cos, sin = math.cos(middle), math.sin(middle)
        if item["percent"] >= _SMALL_SLICE:
            reach = 0 if sweep > 359.9 else 0.66 * _RADIUS
            inside.append({"x": reach * cos, "y": reach * sin, "white": _dark(color), "text": code})
        elif item["value"]:
            outside.append({"edge": (_RADIUS * cos, _RADIUS * sin), "text": code, "cos": cos,
                            "sin": sin})  # fmt: skip

    # Lát nhỏ: ghi ngoài hình, có đường dẫn, mỗi bên tự giãn theo chiều dọc.
    for side in (1, -1):
        group = sorted(
            (o for o in outside if (o["cos"] >= 0) == (side > 0)), key=lambda o: -o["sin"]
        )
        heights = _spread([(_RADIUS + 0.5) * o["sin"] for o in group], 0.42)
        for label, y in zip(group, heights, strict=True):
            x = side * max(math.sqrt(max((_RADIUS + 0.45) ** 2 - y * y, 0)), 1.0)
            label.update(x=x, y=y, anchor="west" if side > 0 else "east")
    right = max([_RADIUS, *(o["x"] + 1.1 for o in outside)])
    return {
        "pie": True,
        "radius": _RADIUS,
        "slices": slices,
        # Chú giải rộng theo nhãn dài nhất, kẻo cột phần trăm nằm xa tên.
        "legend_width": min(
            _LEGEND,
            max(
                len(i["label"]) * _LEGEND / _line_length(i["label"], _LEGEND)
                for i in data["slices"]
            ),
        )
        / _NODE_SCALE
        + 0.3,
        "inside": inside,
        "outside": outside,
        "legend_x": right + 0.5,
        "title": _lines(data["x_label"], 34) if data["x_label"] else "",
    }
