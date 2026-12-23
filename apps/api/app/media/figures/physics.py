"""Phần tính cho sơ đồ lực, thấu kính và mạch điện.

Góc tính bằng độ, ngược chiều kim đồng hồ từ trục x (dùng thẳng cho tọa độ cực của TikZ).
"""

import math
from typing import Any

from app.media.figures.expression import format_number
from app.media.figures.spec import (
    Circuit,
    CircuitComponent,
    ForceDiagram,
    LensRay,
    ParallelGroup,
)

GRAVITY = 9.8
_WEIGHT_LENGTH = 2.0  # độ dài mũi tên P; lực khác vẽ theo tỉ lệ
_MIN_LENGTH = 0.4


def _force_number(magnitude: float) -> str:
    # Dưới 1 N thì giữ ba chữ số có nghĩa, kẻo vật nhẹ bị ghi "0 N".
    digits = 1 if magnitude >= 1 else 2 - math.floor(math.log10(magnitude))
    return format_number(magnitude, digits)


def compute_forces(figure: ForceDiagram) -> dict[str, Any]:
    """Hướng và độ dài các lực, vật trượt hay đứng yên.

    Khóa trả về:
    - scene, angle_degrees (độ nghiêng; mặt nghiêng thấp bên trái, cao bên phải).
    - status: "rest" | "sliding"; acceleration (m/s², 0 khi đứng yên).
    - forces: [{name: "P" | "N" | "Fms" | "T", angle, magnitude (N), length, text}].
      `angle` là hướng mũi tên; `length` là độ dài vẽ (P = 2 đơn vị).
    """
    weight = figure.mass_kg * GRAVITY
    theta = math.radians(figure.angle_degrees)
    status, acceleration = "rest", 0.0
    forces = [("P", 270.0, weight)]
    if figure.scene == "hanging_rope":
        forces.append(("T", 90.0, weight))
    elif figure.scene == "flat_surface":
        # Không có lực kéo nên vật đứng yên và không có ma sát.
        forces.append(("N", 90.0, weight))
    else:
        normal = weight * math.cos(theta)
        forces.append(("N", 90 + figure.angle_degrees, normal))
        friction = figure.friction
        static = friction.static if friction else 0.0
        # Đúng ngưỡng tan θ = μ nghỉ thì vật còn đứng yên.
        if math.tan(theta) <= static * (1 + 1e-9):
            rubbing = weight * math.sin(theta)
        else:
            status = "sliding"
            rubbing = friction.kinetic * normal if friction else 0.0
            acceleration = (weight * math.sin(theta) - rubbing) / figure.mass_kg
        if rubbing > 0:
            forces.append(("Fms", figure.angle_degrees, rubbing))  # ngược chiều trượt: lên dốc
    return {
        "scene": figure.scene,
        "angle_degrees": figure.angle_degrees,
        "status": status,
        "acceleration": acceleration,
        "forces": [
            {
                "name": name,
                "angle": angle,
                "magnitude": magnitude,
                "length": round(max(_MIN_LENGTH, _WEIGHT_LENGTH * magnitude / weight), 3),
                "text": f"{_force_number(magnitude)} N",
            }
            for name, angle, magnitude in forces
        ],
    }


# --- Thấu kính ------------------------------------------------------------------------------------


def compute_lens_image(figure: LensRay) -> dict[str, Any]:
    """Vị trí, chiều và độ lớn của ảnh. Vật ở đúng tiêu điểm thì tia ló song song.

    Trục chính là trục x, thấu kính ở x = 0, ánh sáng đi từ trái sang. Khóa trả về:
    - lens, focal_length.
    - object: {x, height}.
    - image: None nếu ảnh ở vô cực, ngược lại {x, height (âm là ngược chiều), distance (d',
      âm là ảnh ảo), magnification (số dương: cao gấp mấy lần), real, inverted, text}.
    - focal_points: [{name: "F" | "F'", x}].
    - rays: [{solid: [[x, y], ...], dashed: [[x, y], ...]}]; dashed là đường kéo dài (có thể rỗng).
    - bbox: [x_min, y_min, x_max, y_max].
    """
    f, d, h = figure.focal_length, figure.object_distance, figure.object_height
    converging = figure.lens == "converging"
    signed_f = f if converging else -f
    image = None
    if not figure.at_focus:
        distance = d * signed_f / (d - signed_f)
        height = -distance / d * h
        image = {
            "x": distance,  # ảnh ảo có d' âm nên nằm bên trái, cùng phía với vật
            "height": height,
            "distance": distance,
            "magnification": abs(height) / h,
            "real": distance > 0,
            "inverted": height < 0,
            "text": "Ảnh thật, ngược chiều" if distance > 0 else "Ảnh ảo, cùng chiều",
        }
    real = bool(image and image["real"])
    right = max(2 * f, image["x"] * 1.15 if real else 0.0, d if image else 2 * f)

    def outgoing(start: tuple, slope: float) -> list[float]:
        return [right, start[1] + slope * (right - start[0])]

    top, lens_point = [-d, h], [0.0, h]
    # Tia 1 song song trục chính, ló qua F' (hội tụ) hoặc như đi ra từ F (phân kì).
    first = {
        "solid": [top, lens_point, outgoing((0, h), -h / signed_f)],
        "dashed": [],
    }
    # Tia 2 qua quang tâm đi thẳng.
    second = {"solid": [top, [0.0, 0.0], outgoing((0, 0), -h / d)], "dashed": []}
    if image and not real:
        end = [image["x"], image["height"]]
        first["dashed"] = [lens_point, end if converging else [-f, 0.0]]
        if image["x"] < -d:
            second["dashed"] = [top, end]
    rays = [first, second]
    xs = [-d, right, -f, f] + ([image["x"]] if image else [])
    ys = [y for ray in rays for part in ray.values() for _, y in part] + [0.0, h]
    return {
        "lens": figure.lens,
        "focal_length": f,
        "object": {"x": -d, "height": h},
        "image": image,
        # F' là tiêu điểm ảnh: bên phải thấu kính hội tụ, bên trái thấu kính phân kì.
        "focal_points": [{"name": "F", "x": -signed_f}, {"name": "F'", "x": signed_f}],
        "rays": rays,
        "bbox": [min(xs), min(ys), max(xs), max(ys)],
    }


# --- Mạch điện ------------------------------------------------------------------------------------

_PART = 2.0  # bề rộng một linh kiện
_STUB = 0.5  # đoạn dây hai đầu cụm song song
_ROW = 1.5  # khoảng cách giữa hai nhánh
_HEIGHT = 2.5  # khoảng cách dây trên và dây dưới


def _width(element: CircuitComponent | ParallelGroup) -> float:
    if isinstance(element, CircuitComponent):
        return _PART
    return max(len(b) for b in element.branches) * _PART + 2 * _STUB


def layout_circuit(figure: Circuit) -> dict[str, Any]:
    """Vị trí linh kiện và dây nối.

    Mạch là hình chữ nhật: nguồn nằm ở cạnh dưới, các phần còn lại theo thứ tự ở cạnh trên;
    nhánh song song thứ hai trở đi xếp lên phía trên.

    Khóa trả về:
    - components: [{type, label, start: [x, y], end: [x, y]}] (mọi linh kiện nằm ngang);
      nhãn còn nguyên văn, mẫu phải qua escape_latex. Chữ A, V trên đồng hồ phải đứng thẳng.
    - wires: [[[x, y], [x, y]], ...] đoạn dây thẳng.
    - junctions: [[x, y]] chấm nối ở hai đầu cụm song song.
    - width, height.
    """
    bottom = [e for e in figure.loop if isinstance(e, CircuitComponent) and e.type == "source"]
    top = [e for e in figure.loop if e not in bottom]
    if not top:  # chỉ có nguồn thì vẫn cần hai cạnh
        top, bottom = bottom[1:], bottom[:1]
    width = max(sum(map(_width, top)), sum(map(_width, bottom))) + 2 * _STUB
    components: list[dict[str, Any]] = []
    wires: list[list[list[float]]] = []
    junctions: list[list[float]] = []
    height = _HEIGHT

    def wire(x1: float, y1: float, x2: float, y2: float) -> None:
        if (x1, y1) != (x2, y2):
            wires.append([[x1, y1], [x2, y2]])

    def part(item: CircuitComponent, x: float, y: float) -> None:
        components.append(
            {"type": item.type, "label": item.label, "start": [x, y], "end": [x + _PART, y]}
        )

    def row(elements: list, y: float) -> None:
        nonlocal height
        x = (width - sum(map(_width, elements))) / 2
        wire(0.0, y, x, y)
        for element in elements:
            end = x + _width(element)
            if isinstance(element, CircuitComponent):
                part(element, x, y)
            else:
                junctions.extend(([x, y], [end, y]))
                for i, branch in enumerate(element.branches):
                    level = y + i * _ROW
                    height = max(height, level)
                    start = (x + end) / 2 - len(branch) * _PART / 2
                    wire(x, level, start, level)
                    for j, item in enumerate(branch):
                        part(item, start + j * _PART, level)
                    wire(start + len(branch) * _PART, level, end, level)
                    if i:
                        wire(x, level - _ROW, x, level)
                        wire(end, level - _ROW, end, level)
            x = end
        wire(x, y, width, y)

    row(top, _HEIGHT)
    row(bottom, 0.0)
    wire(0.0, 0.0, 0.0, _HEIGHT)
    wire(width, 0.0, width, _HEIGHT)
    return {
        "components": components,
        "wires": wires,
        "junctions": junctions,
        "width": width,
        "height": height,
    }
