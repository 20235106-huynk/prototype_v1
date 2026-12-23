"""Phần tính cho hình phẳng, hình không gian và biểu đồ số liệu.

Góc tính bằng độ, ngược chiều kim đồng hồ từ trục x (dùng thẳng cho tọa độ cực của TikZ).
`angle` của nhãn điểm là hướng đặt tên điểm, luôn chỉ ra phía ngoài hình.
"""

import math
from typing import Any

from app.media.figures.expression import format_number
from app.media.figures.spec import SOLID_VERTEX_NAMES, DataChart, Geometry2D, SolidGeometry

Vector = tuple[float, float]


def _angle(origin: Vector, target: Vector) -> float:
    return round(math.degrees(math.atan2(target[1] - origin[1], target[0] - origin[0])) % 360, 2)


def _centroid(points: list[Vector]) -> Vector:
    return (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))


# --- Hình phẳng -----------------------------------------------------------------------------------


def _foot(p: Vector, a: Vector, b: Vector) -> tuple[Vector, float]:
    """Chân đường vuông góc từ p xuống ab và vị trí của nó trên ab (0 là a, 1 là b)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)
    return (a[0] + t * dx, a[1] + t * dy), t


def _circumcircle(a: Vector, b: Vector, c: Vector) -> tuple[Vector, float]:
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    squares = [p[0] ** 2 + p[1] ** 2 for p in (a, b, c)]
    ux = sum(s * (q[1] - r[1]) for s, q, r in zip(squares, (b, c, a), (c, a, b), strict=True)) / d
    uy = sum(s * (r[0] - q[0]) for s, q, r in zip(squares, (b, c, a), (c, a, b), strict=True)) / d
    return (ux, uy), math.dist((ux, uy), a)


def _incircle(vertices: list[Vector]) -> tuple[Vector, float]:
    """Tâm là giao hai phân giác; đúng cho tam giác và tứ giác ngoại tiếp."""

    def bisector(i: int) -> Vector:
        p = vertices[i]
        units = []
        for q in (vertices[i - 1], vertices[(i + 1) % len(vertices)]):
            length = math.dist(p, q)
            units.append(((q[0] - p[0]) / length, (q[1] - p[1]) / length))
        return (units[0][0] + units[1][0], units[0][1] + units[1][1])

    a, b, u, v = vertices[0], vertices[1], bisector(0), bisector(1)
    t = ((b[0] - a[0]) * v[1] - (b[1] - a[1]) * v[0]) / (u[0] * v[1] - u[1] * v[0])
    center = (a[0] + t * u[0], a[1] + t * u[1])
    return center, math.dist(center, _foot(center, a, b)[0])


def compute_geometry(figure: Geometry2D) -> dict[str, Any]:
    """Chân đường cao, trung điểm, tâm và bán kính đường tròn, vị trí nhãn ở phía ngoài hình.

    Khóa trả về (tọa độ cùng đơn vị với thông số):
    - points: [{name, x, y, angle}] gồm đỉnh, chân đường cao (H), trung điểm (M), tâm (O, I).
    - segments: [{from, to, style: "side" | "altitude" | "median" | "extension"}] theo tên điểm;
      "extension" là phần kéo dài cạnh khi chân đường cao nằm ngoài cạnh (vẽ nét đứt).
    - circles: [{center, x, y, radius}].
    - right_angles: [[tên điểm trên cạnh, tên chân, đỉnh]] để đánh dấu góc vuông.
    - bbox: [x_min, y_min, x_max, y_max] bao cả đường tròn, để mẫu tự co giãn.
    """
    names = [p.name for p in figure.points]
    vertices = [(p.x, p.y) for p in figure.points]
    center = _centroid(vertices)
    points = [
        {"name": n, "x": x, "y": y, "angle": _angle(center, (x, y))}
        for n, (x, y) in zip(names, vertices, strict=True)
    ]
    segments = [
        {"from": a, "to": b, "style": "side"}
        for a, b in zip(names, names[1:] + names[:1], strict=True)
    ]
    circles: list[dict[str, Any]] = []
    right_angles: list[list[str]] = []
    used = set(names)

    def add_point(base: str, at: Vector, angle: float) -> str:
        """Điểm trùng đỉnh đã có (chân đường cao của góc vuông) thì dùng lại tên đỉnh."""
        for p in points:
            if math.dist((p["x"], p["y"]), at) < 1e-9 * (1 + math.hypot(*at)):
                return p["name"]
        name, i = base, 1
        while name in used:
            name, i = f"{base}{i}", i + 1
        used.add(name)
        points.append({"name": name, "x": at[0], "y": at[1], "angle": angle})
        return name

    for item in figure.constructions:
        if item.type in ("circumcircle", "incircle"):
            if item.type == "circumcircle":
                at, radius = _circumcircle(*vertices[:3])
                base = "O"
            else:
                at, radius = _incircle(vertices)
                base = "I"
            name = add_point(base, at, 45.0)
            circles.append({"center": name, "x": at[0], "y": at[1], "radius": radius})
            continue
        i = names.index(item.vertex)
        apex, (j, k) = vertices[i], [n for n in range(3) if n != i]
        a, b = vertices[j], vertices[k]
        if item.type == "median":
            middle = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            foot = add_point("M", middle, _angle(apex, middle))
            segments.append({"from": names[i], "to": foot, "style": "median"})
            continue
        at, t = _foot(apex, a, b)
        foot = add_point("H", at, _angle(apex, at))
        segments.append({"from": names[i], "to": foot, "style": "altitude"})
        if t < -1e-9 or t > 1 + 1e-9:
            end = names[j] if t < 0 else names[k]
            segments.append({"from": end, "to": foot, "style": "extension"})
        side = names[j] if foot != names[j] else names[k]
        right_angles.append([side, foot, names[i]])

    xs = [p["x"] for p in points] + [c["x"] + s * c["radius"] for c in circles for s in (-1, 1)]
    ys = [p["y"] for p in points] + [c["y"] + s * c["radius"] for c in circles for s in (-1, 1)]
    return {
        "points": points,
        "segments": segments,
        "circles": circles,
        "right_angles": right_angles,
        "bbox": [min(xs), min(ys), max(xs), max(ys)],
    }


# --- Hình không gian ------------------------------------------------------------------------------

# Phép chiếu xiên kiểu sách giáo khoa: chiều sâu y đi lên chéo sang phải.
_DEPTH_X, _DEPTH_Y = 0.35, 0.3

# Mỗi khối đa diện: tọa độ 3 chiều (x sang phải, y ra xa, z lên trên) và các mặt.
_POLYHEDRA: dict[str, tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]] = {
    "triangular_pyramid": (
        [(2.0, 1.2, 4.0), (0, 1.8, 0), (1.6, 0, 0), (4.5, 1.8, 0)],
        [(1, 2, 3), (0, 1, 2), (0, 2, 3), (0, 3, 1)],
    ),
    "square_pyramid": (
        [(2.0, 2.0, 4.0), (0, 4, 0), (0, 0, 0), (4, 0, 0), (4, 4, 0)],
        [(1, 2, 3, 4), (0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)],
    ),
    "triangular_prism": (
        [(0, 2, 0), (1.5, 0, 0), (4, 2, 0), (0, 2, 3.5), (1.5, 0, 3.5), (4, 2, 3.5)],
        [(0, 1, 2), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)],
    ),
    "box": (
        [
            (x, y, z)
            for z in (0, 3)
            for x, y in ((0, 3), (0, 0), (4, 0), (4, 3))
        ],
        [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
    ),
}


def _project(p: tuple[float, float, float]) -> Vector:
    return (round(p[0] + _DEPTH_X * p[1], 4), round(p[2] + _DEPTH_Y * p[1], 4))


def _visible(face: tuple[int, ...], vertices: list, inside: list[float]) -> bool:
    """Mặt nhìn thấy khi pháp tuyến hướng ra ngoài quay về phía người xem."""
    a, b, c = (vertices[i] for i in face[:3])
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    normal = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    if sum(n * (a[i] - inside[i]) for i, n in enumerate(normal)) < 0:
        normal = [-n for n in normal]
    toward_viewer = (_DEPTH_X, -1, _DEPTH_Y)
    return sum(n * d for n, d in zip(normal, toward_viewer, strict=True)) > 0


def _polyhedron(solid: str, names: list[str]) -> dict[str, Any]:
    vertices, faces = _POLYHEDRA[solid]
    inside = [sum(v[i] for v in vertices) / len(vertices) for i in range(3)]
    edges: dict[tuple[int, int], bool] = {}
    for face in faces:
        seen = _visible(face, vertices, inside)
        for a, b in zip(face, face[1:] + face[:1], strict=True):
            key = (min(a, b), max(a, b))
            edges[key] = edges.get(key, True) and not seen  # khuất khi cả hai mặt kề đều khuất
    flat = [_project(v) for v in vertices]
    middle = _centroid(flat)
    return {
        "points": [
            {"name": n, "x": x, "y": y, "angle": _angle(middle, (x, y))}
            for n, (x, y) in zip(names, flat, strict=True)
        ],
        "edges": [
            {"from": names[a], "to": names[b], "hidden": hidden}
            for (a, b), hidden in sorted(edges.items())
        ],
        "arcs": [],
    }


def _arc(cy: float, rx: float, ry: float, start: float, end: float, hidden: bool) -> dict:
    return {"cx": 0.0, "cy": cy, "rx": rx, "ry": ry, "start": start, "end": end, "hidden": hidden}


def _round_solid(solid: str, names: list[str]) -> dict[str, Any]:
    rx, ry, height = 2.0, 0.6, 4.0

    def point(name: str, x: float, y: float, angle: float) -> dict:
        return {"name": name, "x": x, "y": y, "angle": angle}

    def edge(a: str, b: str, hidden: bool) -> dict:
        return {"from": a, "to": b, "hidden": hidden}

    if solid == "sphere":
        return {
            "points": [point(names[0], 0.0, 0.0, 90.0)],
            "edges": [],
            "arcs": [
                _arc(0.0, rx, rx, 0, 360, False),
                _arc(0.0, rx, ry, 180, 360, False),
                _arc(0.0, rx, ry, 0, 180, True),
            ],
        }
    # Hai điểm "_L", "_R" không có nhãn, chỉ để nối đường sinh.
    if solid == "cylinder":
        low, high = names
        return {
            "points": [
                point(low, 0.0, 0.0, 270.0),
                point(high, 0.0, height, 90.0),
                point("_L", -rx, 0.0, 180.0),
                point("_R", rx, 0.0, 0.0),
                point("_LT", -rx, height, 180.0),
                point("_RT", rx, height, 0.0),
            ],
            "edges": [edge("_L", "_LT", False), edge("_R", "_RT", False), edge(low, high, True)],
            "arcs": [
                _arc(height, rx, ry, 0, 360, False),
                _arc(0.0, rx, ry, 180, 360, False),
                _arc(0.0, rx, ry, 0, 180, True),
            ],
        }
    apex, center = names
    # Đường sinh tiếp xúc với elip đáy tại góc theta, không phải ở hai đầu trục lớn.
    theta = math.degrees(math.asin(ry / height))
    x = round(rx * math.cos(math.radians(theta)), 4)
    y = round(ry * ry / height, 4)
    theta = round(theta, 2)
    return {
        "points": [
            point(apex, 0.0, height, 90.0),
            point(center, 0.0, 0.0, 270.0),
            point("_L", -x, y, 180.0),
            point("_R", x, y, 0.0),
        ],
        "edges": [
            edge(apex, "_L", False),
            edge(apex, "_R", False),
            edge(apex, center, True),
            edge(center, "_R", True),
        ],
        "arcs": [
            _arc(0.0, rx, ry, 180 - theta, 360 + theta, False),
            _arc(0.0, rx, ry, theta, 180 - theta, True),
        ],
    }


def compute_solid(figure: SolidGeometry) -> dict[str, Any]:
    """Vị trí đỉnh và nét khuất theo mẫu của từng khối (tọa độ 2 chiều đã chiếu).

    Khóa trả về:
    - solid: loại khối.
    - points: [{name, x, y, angle}]; tên bắt đầu bằng "_" là điểm phụ, không ghi nhãn.
    - edges: [{from, to, hidden}]; hidden thì vẽ nét đứt.
    - arcs: [{cx, cy, rx, ry, start, end, hidden}] cung elip của nón, trụ, cầu.
    """
    names = figure.vertex_names or SOLID_VERTEX_NAMES[figure.solid]
    build = _polyhedron if figure.solid in _POLYHEDRA else _round_solid
    return {"solid": figure.solid, **build(figure.solid, names)}


# --- Biểu đồ số liệu ------------------------------------------------------------------------------


def _nice_step(span: float) -> float:
    """Bước chia 1, 2 hoặc 5 nhân lũy thừa 10, khoảng 5 vạch."""
    raw = span / 5
    power = 10 ** math.floor(math.log10(raw))
    return next(m * power for m in (1, 2, 5, 10) if m * power >= raw)


def _percents(values: list[float]) -> list[float]:
    """Làm tròn một chữ số sao cho tổng vẫn đúng 100 (phương pháp số dư lớn nhất)."""
    total = sum(values)
    exact = [v / total * 1000 for v in values]
    units = [math.floor(e) for e in exact]
    by_remainder = sorted(range(len(values)), key=lambda i: units[i] - exact[i])
    for i in by_remainder[: 1000 - sum(units)]:
        units[i] += 1
    return [u / 10 for u in units]


def compute_chart(figure: DataChart) -> dict[str, Any]:
    """Thang chia trục, tỷ lệ phần trăm. Nhãn còn nguyên văn, mẫu phải qua escape_latex.

    Khóa trả về:
    - chart_type, x_label, y_label.
    - Cột và đường: y_min, y_max, y_step, ticks: [{value, text}],
      items: [{label, value, text}].
    - Quạt: slices: [{label, value, percent, text, start, end}]; bắt đầu từ 12 giờ (90 độ),
      quay theo chiều kim đồng hồ nên end < start.
    """
    result: dict[str, Any] = {
        "chart_type": figure.chart_type,
        "x_label": figure.x_label,
        "y_label": figure.y_label,
    }
    pairs = list(zip(figure.labels, figure.values, strict=True))
    if figure.chart_type == "pie":
        angle = 90.0
        slices = []
        for (label, value), percent in zip(pairs, _percents(figure.values), strict=True):
            end = angle - 360 * value / sum(figure.values)
            slices.append(
                {
                    "label": label,
                    "value": value,
                    "percent": percent,
                    "text": f"{format_number(percent, 1)}%",
                    "start": round(angle, 3),
                    "end": round(end, 3),
                }
            )
            angle = end
        return {**result, "slices": slices}

    low, high = min(0.0, *figure.values), max(0.0, *figure.values)
    step = _nice_step((high - low) or 5)
    first = math.floor(low / step + 1e-9)
    last = max(math.ceil(high / step - 1e-9), first + 1)
    digits = max(0, -math.floor(math.log10(step)))
    ticks = [
        {"value": round(i * step, digits), "text": format_number(i * step, digits)}
        for i in range(first, last + 1)
    ]
    return {
        **result,
        "y_min": ticks[0]["value"],
        "y_max": ticks[-1]["value"],
        "y_step": step,
        "ticks": ticks,
        "items": [{"label": la, "value": v, "text": format_number(v, 4)} for la, v in pairs],
    }
