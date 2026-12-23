"""Đổi số liệu của physics.py thành dữ liệu cho mẫu: tọa độ cm, nhãn và chỗ đặt nhãn."""

import math
import re
from typing import Any

from app.media.figures.expression import format_number
from app.media.figures.physics import compute_forces, compute_lens_image, layout_circuit
from app.media.figures.renderer import Tex, escape_latex
from app.media.figures.spec import Circuit, ForceDiagram, LensRay

Point = tuple[float, float]


def _polar(origin: Point, angle: float, length: float) -> Point:
    radians = math.radians(angle)
    return origin[0] + length * math.cos(radians), origin[1] + length * math.sin(radians)


# --- Sơ đồ lực ------------------------------------------------------------------------------------

_FORCE_CM = 1.6  # một đơn vị độ dài lực (P = 2 đơn vị)
_BLOCK_WIDTH, _BLOCK_HEIGHT = 1.2, 0.8
_SLOPE_WIDTH, _SLOPE_HEIGHT = 9.0, 6.5
_FORCE_NAMES = {"P": "P", "N": "N", "T": "T", "Fms": "F"}


def _block(base: Point, tilt: float) -> list[Point]:
    """Bốn góc của vật đứng trên mặt tại điểm base (giữa đáy)."""
    left = _polar(base, tilt + 180, _BLOCK_WIDTH / 2)
    right = _polar(base, tilt, _BLOCK_WIDTH / 2)
    return [
        left,
        right,
        _polar(right, tilt + 90, _BLOCK_HEIGHT),
        _polar(left, tilt + 90, _BLOCK_HEIGHT),
    ]


def _hatch(y: float, away: int) -> list[tuple[Point, Point]]:
    """Nét gạch chéo của mặt sàn (away = -1) hoặc trần (away = 1)."""
    return [((x / 2, y), (x / 2 - 0.25, y + 0.25 * away)) for x in range(-6, 7)]


def _angle_mark(angle: float) -> dict[str, Any]:
    radius = 3.0 if angle < 25 else 0.6 if angle > 60 else 1.0
    text = Tex(rf"$\alpha = {format_number(angle).replace(',', '{,}')}^\circ$")
    if angle < 25:  # góc quá hẹp không chứa được chữ
        position, anchor = (radius, -0.1), "north"
    elif angle > 60:  # chân dốc quá hẹp, đặt chữ bên ngoài tam giác
        position, anchor = (-0.15, 0.15), "south east"
    else:
        position, anchor = _polar((0, 0), angle / 2, radius + 0.85), "center"
    return {
        "radius": radius,
        "degrees": angle,
        "position": position,
        "anchor": anchor,
        "text": text,
    }


def _force_label(name: str, end: Point, angle: float, tilt: float) -> tuple[Point, float]:
    """Điểm đặt nhãn và neo của nó, tránh đè lên vật, mặt và dây."""
    above = (end[0], end[1] + 0.1), 270
    if name == "T":  # nằm cạnh dây
        return (end[0] + 0.15, end[1]), 180
    if name == "Fms":
        if tilt > 60:
            return above
        return _polar(end, tilt + 90, 0.5), tilt - 90  # phía trên vật
    if name == "P" and tilt > 60:  # nằm ngoài tam giác, bên trái mặt dốc
        left = min(end[0], end[1] / math.tan(math.radians(tilt)))  # trái cả dốc lẫn mũi tên
        return (left - 0.15, end[1] + 0.3), 0
    if name == "P" and tilt > 0 and 0 < end[1] < 1.2:  # không nằm vắt qua đáy dốc
        return (end[0], -0.1), 90
    return _polar(end, angle, 0.1), angle + 180


def _force_arrow(force: dict[str, Any], center: Point, tilt: float) -> dict[str, Any]:
    name, angle = force["name"], force["angle"]
    end = _polar(center, angle, force["length"] * _FORCE_CM)
    position, anchor = _force_label(name, end, angle, tilt)
    subscript = "_{ms}" if name == "Fms" else ""
    symbol = Tex(rf"$\vec{{{_FORCE_NAMES[name]}}}{subscript}$")
    return {
        "end": end,
        "name": symbol,
        "value": force["text"],
        "position": position,
        "anchor": round(anchor % 360),
    }


def force_context(figure: ForceDiagram) -> dict[str, Any]:
    data = compute_forces(figure)
    scene, tilt = data["scene"], data["angle_degrees"]
    lines: list[tuple[Point, Point]] = []
    hatch: list[tuple[Point, Point]] = []
    slope: list[Point] = []
    mark = None
    if scene == "inclined_plane":
        radians = math.radians(tilt)
        length = min(_SLOPE_WIDTH / math.cos(radians), _SLOPE_HEIGHT / math.sin(radians))
        slope = [(0.0, 0.0), _polar((0, 0), tilt, length), (length * math.cos(radians), 0.0)]
        base = _polar((0, 0), tilt, length * (0.65 if tilt > 60 else 0.55))
        mark = _angle_mark(tilt)
        if slope[2][0] < mark["radius"]:  # chân dốc quá hẹp: kéo dài đáy cho cung góc
            lines = [(slope[2], (mark["radius"] + 0.2, 0.0))]
    elif scene == "flat_surface":
        base = (0.0, 0.0)
        lines, hatch = [((-3.0, 0.0), (3.0, 0.0))], _hatch(0.0, -1)
    else:
        base = (0.0, 0.0)
        ceiling = _BLOCK_HEIGHT + 3.5
        lines = [((-3.0, ceiling), (3.0, ceiling)), ((0.0, _BLOCK_HEIGHT), (0.0, ceiling))]
        hatch = _hatch(ceiling, 1)
    center = _polar(base, tilt + 90, _BLOCK_HEIGHT / 2)
    forces = [_force_arrow(f, center, tilt) for f in data["forces"]]
    low = min([0.0] + [f["position"][1] - 1.0 for f in forces]) - 0.5  # dưới mọi nhãn lực
    xs = [x for x, _ in slope] or [0.0]
    return {
        "lines": lines,
        "hatch": hatch,
        "slope": slope,
        "mark": mark,
        "block": _block(base, tilt),
        "center": center,
        "forces": forces,
        "status": "Vật đứng yên" if data["status"] == "rest" else "Vật trượt xuống",
        "status_position": ((min(xs) + max(xs)) / 2, low),
    }


# --- Thấu kính ------------------------------------------------------------------------------------

_LENS_WIDTH = 13.0
_TALLEST = 3.0  # cm, chiều cao của vật hoặc ảnh, lấy cái lớn hơn
_CLIP = 1.6  # tia ló dừng ở bội số này của _TALLEST, kẻo vật bị thu quá nhỏ


def _clip(line: list[Point], limit: float) -> list[Point]:
    """Cắt đoạn cuối tại |y| = limit; điểm cắt vẫn nằm trên tia."""
    (x0, y0), (x1, y1) = line[-2], line[-1]
    if abs(y1) <= limit:
        return line
    edge = math.copysign(limit, y1)
    part = (edge - y0) / (y1 - y0)
    return [*line[:-1], (x0 + part * (x1 - x0), edge)]


def _axis_labels(marks: list[tuple[float, str, bool]]) -> list[dict[str, Any]]:
    """Nhãn điểm trên trục chính (x, chữ, ở dưới). Trùng nhau thì gộp, sát nhau thì so le."""
    placed: list[dict[str, Any]] = []
    for x, text, below in marks:
        near = [p for p in placed if p["below"] == below and abs(p["x"] - x) < 0.5]
        # Chỉ gộp điểm trùng thật: A sát F mà ghi "A ≡ F" là dạy sai.
        same = next((p for p in near if math.isclose(p["x"], x, abs_tol=1e-6)), None)
        if same:
            same["text"] = Tex(rf"{same['text']} $\equiv$ {text}")
        else:
            placed.append({"x": x, "text": Tex(text), "below": below, "level": len(near)})
    for label in placed:
        offset = 0.12 + 0.42 * label.pop("level")
        label["y"] = -offset if label["below"] else offset
        label["anchor"] = "north" if label.pop("below") else "south"
    return placed


def lens_context(figure: LensRay) -> dict[str, Any]:
    data = compute_lens_image(figure)
    image, obj = data["image"], data["object"]
    x_min, _, x_max, _ = data["bbox"]
    sx = _LENS_WIDTH / (x_max - x_min)
    sy = _TALLEST / max(obj["height"], abs(image["height"]) if image else 0.0)
    limit = _TALLEST * _CLIP

    def scale(points: list) -> list[Point]:
        return [(x * sx, y * sy) for x, y in points]

    rays = [
        {part: _clip(scale(ray[part]), limit) if ray[part] else [] for part in ("solid", "dashed")}
        for ray in data["rays"]
    ]
    foot = obj["x"] * sx
    top = (foot, obj["height"] * sy)
    marks = [(foot, "$A$", True)]
    picture = None
    if image:
        tip = (image["x"] * sx, image["height"] * sy)
        picture = {"foot": (tip[0], 0.0), "tip": tip, "real": image["real"]}
        marks.append((tip[0], "$A'$", not image["inverted"]))
    focal = [(p["x"] * sx, "$F'$" if p["name"] == "F'" else "$F$") for p in data["focal_points"]]
    marks += [(x, name, True) for x, name in focal]
    heights = [y for ray in rays for part in ray.values() for _, y in part]
    half = max(obj["height"] * sy + 0.6, 2.2)
    return {
        "converging": data["lens"] == "converging",
        "axis": (x_min * sx - 0.6, x_max * sx + 0.4),
        "half": half,
        "object": {"foot": (foot, 0.0), "tip": top},
        "image": picture,
        "focal": [x for x, _ in focal],
        "rays": rays,
        "labels": _axis_labels(marks),
        # Có điểm sát bên trái quang tâm thì chữ O sang bên phải.
        "origin_anchor": "north west" if any(-0.8 < x < 0 for x, _, _ in marks) else "north east",
        "caption": image["text"] if image else "Tia ló song song, ảnh ở vô cực",
        "caption_position": ((x_min + x_max) / 2 * sx, min(heights + [-half]) - 0.7),
    }


# --- Mạch điện ------------------------------------------------------------------------------------

_CIRCUIT_X, _CIRCUIT_Y = 1.2, 1.5  # cm mỗi đơn vị bố trí
_SYMBOLS = {
    "source": "battery1",
    "resistor": "R",
    "capacitor": "C",
    "lamp": "lamp",
    "switch": "nos",
    "ammeter": "rmeter, t=A",
    "voltmeter": "rmeter, t=V",
}
# Chỉ mẫu chữ + số (R1, R_1, Đ2); "12V" hay "m2/s" trong từ dài hơn thì để nguyên.
_INDEXED = re.compile(r"(?<![^\W_])([^\W\d_])(?:\\_)?(\d{1,3})(?![^\W_])")
# Phông chữ thường không có các chữ Hi Lạp này.
_GREEK = {"\u03a9": r"$\Omega$", "\u2126": r"$\Omega$", "\u03bc": r"$\mu$", "\u00b5": r"$\mu$"}


def component_label(text: str) -> Tex:
    """Thoát ký tự trước, rồi mới thêm chỉ số dưới: nhãn không chèn được lệnh nào."""
    code = _INDEXED.sub(r"\1\\textsubscript{\2}", escape_latex(text))
    return Tex(code.translate(str.maketrans(_GREEK)))


def circuit_context(figure: Circuit) -> dict[str, Any]:
    data = layout_circuit(figure)

    def scale(point: list[float]) -> Point:
        return point[0] * _CIRCUIT_X, point[1] * _CIRCUIT_Y

    components = []
    for item in data["components"]:
        start, end = scale(item["start"]), scale(item["end"])
        below = item["start"][1] == 0  # cạnh dưới thì nhãn ở ngoài mạch
        components.append(
            {
                "symbol": Tex(_SYMBOLS[item["type"]]),
                "start": start,
                "end": end,
                "label": component_label(item["label"]),
                "position": ((start[0] + end[0]) / 2, start[1] + (-0.55 if below else 0.5)),
                "anchor": "north" if below else "south",
            }
        )
    return {
        "components": components,
        "wires": [(scale(a), scale(b)) for a, b in data["wires"]],
        "junctions": [scale(p) for p in data["junctions"]],
    }
