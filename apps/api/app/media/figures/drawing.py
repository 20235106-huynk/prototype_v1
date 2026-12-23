"""Đổi số liệu của functions.py thành dữ liệu cho mẫu: tọa độ cm, chỗ đặt nhãn, mã tkz-tab."""

import math
from fractions import Fraction
from typing import Any, NamedTuple

from app.media.figures.expression import TRIG, Node, evaluate, format_number, has_x, parse_tree
from app.media.figures.functions import compute_graph, compute_variation
from app.media.figures.renderer import FigureError, Tex
from app.media.figures.spec import FunctionGraph, VariationTable

Point = tuple[float, float]

_WIDTH, _HEIGHT = 11.0, 8.5  # cm
_OVERHANG = 0.55  # trục dài hơn khung một đoạn để chứa mũi tên và tên trục
_LABEL_HEIGHT = 0.34
_MAX_TURNS, _MAX_POLES = 16, 8  # nhiều hơn thì nét dính thành mảng, không đọc được
_BROKEN = -0.8  # vị trí trục khi số 0 nằm ngoài khung, chừa chỗ cho dấu ngắt trục


# --- Nhãn số --------------------------------------------------------------------------------------


def _number(value: float, step: float = 0) -> str:
    """Số trên trục. Số rất nhỏ cần thêm chữ số, số rất lớn mà tròn thì viết a·10^n."""
    if abs(value) < (step * 1e-6 if step else 1e-12):
        return "0"
    if abs(value) >= 1e5:
        power = math.floor(math.log10(abs(value)) + 1e-9)
        head = round(value / 10**power, 2)
        # Chỉ viết a·10^n khi không mất chữ số, kẻo hai vạch khác nhau cùng một nhãn.
        if abs(head * 10**power - value) <= (step * 0.01 if step else abs(value) * 1e-12):
            text = format_number(head).replace(",", "{,}")
            text = {"1": "", "-1": "-"}.get(text, text + r"\cdot ")
            return f"{text}10^{{{power}}}"
    digits = 2 if abs(value) >= 0.1 else 1 - math.floor(math.log10(abs(value)))
    if step:
        digits = max(0, -math.floor(math.log10(step) + 1e-9)) + 1
    return format_number(value, digits).replace(",", "{,}")


def _pi_number(value: float) -> str | None:
    """Hàm lượng giác ghi hoành độ theo π như sách giáo khoa."""
    ratio = Fraction(value / math.pi).limit_denominator(6)
    if ratio == 0 or abs(ratio * math.pi - value) > 1e-6:
        return None
    top = {1: "", -1: "-"}.get(ratio.numerator, str(ratio.numerator))
    if ratio.denominator == 1:
        return rf"{top}\pi"
    sign = "-" if ratio < 0 else ""
    return rf"{sign}\frac{{{top.lstrip('-')}\pi}}{{{ratio.denominator}}}"


def _text_width(math_code: str) -> float:
    """Ước lượng bề rộng nhãn (cm) để dò chỗ đè nhau."""
    if r"\frac" in math_code:
        return 0.5 if len(math_code) < 16 else 0.65
    plain = math_code.replace("{,}", ",").replace(r"\cdot ", "·").replace(r"\pi", "π")
    plain = plain.replace("^{", "").replace("}", "")
    return 0.19 * len(plain) + 0.04


# --- Đặt nhãn -------------------------------------------------------------------------------------


class _Box(NamedTuple):
    x: float
    y: float
    width: float
    height: float

    def covers(self, point: Point) -> bool:
        return (
            abs(point[0] - self.x) < self.width / 2 + 0.03
            and abs(point[1] - self.y) < self.height / 2 + 0.03
        )

    def overlaps(self, other: "_Box") -> bool:
        return (
            abs(self.x - other.x) < (self.width + other.width) / 2 + 0.06
            and abs(self.y - other.y) < (self.height + other.height) / 2 + 0.02
        )


def _dense(path: list[Point]) -> list[Point]:
    points = path[:1]
    for (ax, ay), (bx, by) in zip(path, path[1:], strict=False):
        count = max(1, math.ceil(math.hypot(bx - ax, by - ay) / 0.04))
        points += [(ax + (bx - ax) * i / count, ay + (by - ay) * i / count) for i in range(1, count + 1)]
    return points


class _Labels:
    """Chọn cho mỗi nhãn chỗ đè lên ít nét và ít nhãn khác nhất."""

    def __init__(self, paths: list[list[Point]]) -> None:
        self.ink = [p for path in paths for p in _dense(path)]
        self.boxes: list[_Box] = []
        self.used: set[tuple[str, str]] = set()
        self.items: list[dict[str, Any]] = []

    def add(
        self,
        math_code: str,
        spots: list[Point],
        *,
        required: bool = True,
        size: tuple[float, float] | None = None,
    ) -> bool:
        width, height = size or (
            _text_width(math_code),
            0.75 if r"\frac" in math_code else _LABEL_HEIGHT,
        )

        def cost(spot: Point) -> int:
            box = _Box(*spot, width, height)
            return sum(box.covers(p) for p in self.ink) + 1000 * sum(map(box.overlaps, self.boxes))

        best = min(spots, key=cost)  # ngang nhau thì lấy chỗ đứng trước
        # Nhãn bắt buộc được đè nét nếu hết chỗ, nhưng không nhãn nào được đè nhãn khác.
        if cost(best) >= (1000 if required else 1):
            return False
        self.boxes.append(_Box(*best, width, height))
        self.items.append({"x": best[0], "y": best[1], "text": Tex(f"${math_code}$")})
        return True


# --- Đồ thị ---------------------------------------------------------------------------------------


def _view(low: float, high: float) -> tuple[float, float]:
    """Kéo khung tới số 0 để thấy gốc O, trừ khi 0 quá xa làm đồ thị bị bẹp."""
    span = high - low
    if 0 < low <= span:
        return -0.08 * (high - 0), high
    if 0 < -high <= span:
        return low, -0.08 * low
    return low, high


def _step(span: float, parts: int) -> float:
    rough = span / parts
    unit = 10 ** math.floor(math.log10(rough))
    return next(unit * k for k in (1, 2, 5, 10) if unit * k >= rough)


def _ticks(low: float, high: float, step: float) -> list[float]:
    values = [k * step for k in range(math.ceil(low / step), math.floor(high / step) + 1)]
    return [v for v in values if abs(v) > step / 2]


def _thin(run: list[Point]) -> list[Point]:
    """Bỏ điểm sát nhau (lấy mẫu dồn ở hai đầu) để file TeX gọn."""
    kept = run[:1]
    for point in run[1:-1]:
        if math.dist(point, kept[-1]) >= 0.03:
            kept.append(point)
    return kept + run[-1:]


def _uses_trig(node: Node) -> bool:
    if node[0] in TRIG and has_x(node):
        return True
    return any(isinstance(a, tuple) and _uses_trig(a) for a in node[1:])


def _turns(run: list) -> int:
    """Số lần nét đổi chiều lên xuống."""
    rises = [b[1] > a[1] for a, b in zip(run, run[1:], strict=False) if b[1] != a[1]]
    return sum(a != b for a, b in zip(rises, rises[1:], strict=False))


def _check_readable(data: dict[str, Any]) -> None:
    turns = sum(map(_turns, data["segments"]))
    if turns > _MAX_TURNS or len(data["asymptotes"]["vertical"]) > _MAX_POLES:
        raise FigureError("Đồ thị quá dày trong khoảng x đã chọn, hãy thu hẹp khoảng.")
    size = max(abs(data["y_min"]), abs(data["y_max"]))
    if data["y_max"] - data["y_min"] <= size * 1e-9:  # sai số dấu phẩy động sẽ thành bậc thang
        raise FigureError("Hàm số thay đổi quá ít so với giá trị của nó, không vẽ được đồ thị.")


def graph_context(figure: FunctionGraph) -> dict[str, Any]:
    data = compute_graph(figure)
    _check_readable(data)
    tree = parse_tree(figure.expression)
    x_low, x_high = _view(data["x_min"], data["x_max"])
    y_low, y_high = _view(data["y_min"], data["y_max"])

    def px(x: float) -> float:
        return (x - x_low) / (x_high - x_low) * _WIDTH

    def py(y: float) -> float:
        return (y - y_low) / (y_high - y_low) * _HEIGHT

    has_x_zero, has_y_zero = x_low <= 0 <= x_high, y_low <= 0 <= y_high
    # Số 0 ngoài khung thì tách trục ra và ngắt trục, để không bị đọc nhầm là Ox, Oy.
    axis_x = px(0) if has_x_zero else _BROKEN
    axis_y = py(0) if has_y_zero else _BROKEN
    x_end, y_end = _WIDTH + _OVERHANG, _HEIGHT + _OVERHANG
    x_start, y_start = min(-0.2, axis_x - 0.2), min(-0.2, axis_y - 0.2)
    axes = [((x_start, axis_y), (x_end, axis_y)), ((axis_x, y_start), (axis_x, y_end))]
    gaps, slashes = [], []
    if not has_x_zero:
        gaps.append(((_BROKEN / 2 - 0.08, axis_y), (_BROKEN / 2 + 0.08, axis_y)))
        for x in (_BROKEN / 2 - 0.08, _BROKEN / 2 + 0.08):
            slashes.append(((x - 0.06, axis_y - 0.14), (x + 0.06, axis_y + 0.14)))
    if not has_y_zero:
        gaps.append(((axis_x, _BROKEN / 2 - 0.08), (axis_x, _BROKEN / 2 + 0.08)))
        for y in (_BROKEN / 2 - 0.08, _BROKEN / 2 + 0.08):
            slashes.append(((axis_x - 0.14, y - 0.06), (axis_x + 0.14, y + 0.06)))

    curves = [_thin([(px(x), py(y)) for x, y in segment]) for segment in data["segments"]]
    holes = _holes(tree, data["segments"], px, py)
    dots = [(px(e["x"]), py(e["y"])) for e in data["extrema"]]
    guides = []
    for x, y in dots:
        if abs(y - axis_y) > 0.05:
            guides.append(((x, y), (x, axis_y)))
        if abs(x - axis_x) > 0.05:
            guides.append(((x, y), (axis_x, y)))

    asymptotes = []
    lines = data["asymptotes"]
    for line in lines["vertical"]:
        if abs(px(line["x"]) - axis_x) > 0.05:  # trùng trục thì trục đã là tiệm cận
            asymptotes.append(((px(line["x"]), 0.0), (px(line["x"]), _HEIGHT)))
    for line in lines["horizontal"]:
        if y_low < line["y"] < y_high and abs(py(line["y"]) - axis_y) > 0.05:
            asymptotes.append(((0.0, py(line["y"])), (_WIDTH, py(line["y"]))))
    for line in lines["oblique"]:
        ends = _clip_line(line["slope"], line["intercept"], (x_low, x_high), (y_low, y_high))
        if ends:
            asymptotes.append(tuple((px(x), py(y)) for x, y in ends))

    labels = _Labels([*curves, *map(list, [*axes, *guides, *asymptotes])])
    if has_x_zero and has_y_zero:
        labels.add("O", [(axis_x + dx, axis_y + dy) for dy in (-0.27, 0.27) for dx in (-0.22, 0.22)])
    labels.add("x", [(x_end - 0.1, axis_y - 0.3), (x_end - 0.1, axis_y + 0.3)])
    labels.add("y", [(axis_x - 0.27, y_end - 0.1), (axis_x + 0.27, y_end - 0.1)])

    ticks: list[tuple[Point, Point]] = [*slashes]
    trig = _uses_trig(tree)

    def x_label(value: float, up_first: bool, step: float = 0, required: bool = True) -> None:
        x = px(value)
        if abs(x - axis_x) < 0.05 and has_x_zero:
            return
        text = (trig and _pi_number(value)) or _number(value, step)
        drop = 0.52 if r"\frac" in text else 0.29
        offsets = (drop, -drop) if up_first else (-drop, drop)
        side = _text_width(text) / 2 + 0.1
        spots = [(x + dx, axis_y + dy) for dx in (0, side, -side) for dy in offsets]
        if labels.add(text, spots if required else spots[:2], required=required):
            ticks.append(((x, axis_y - 0.07), (x, axis_y + 0.07)))

    def y_label(value: float, right_first: bool, step: float = 0, required: bool = True) -> None:
        y = py(value)
        if abs(y - axis_y) < 0.05 and has_y_zero:
            return
        text = _number(value, step)
        if ("y", text) in labels.used:  # hai cực trị cùng tung độ chỉ ghi một lần
            return
        gap = _text_width(text) / 2 + 0.14
        offsets = (gap, -gap) if right_first else (-gap, gap)
        rise = 0.42 if r"\frac" in text else 0.26
        spots = [(axis_x + dx, y + dy) for dy in (0, rise, -rise) for dx in offsets]
        if labels.add(text, spots if required else spots[:2], required=required):
            labels.used.add(("y", text))
            ticks.append(((axis_x - 0.07, y), (axis_x + 0.07, y)))

    # Số của cực trị và tiệm cận đặt trước; vạch chia thường chỉ chen vào chỗ còn trống.
    marked_x, marked_y = [], []
    for extremum, (x, y) in zip(data["extrema"], dots, strict=True):
        x_label(extremum["x"], up_first=y < axis_y - 0.05)
        y_label(extremum["y"], right_first=x < axis_x - 0.05)
        marked_x.append(x)
        marked_y.append(y)
    for line in lines["vertical"]:
        x_label(line["x"], up_first=False)
        marked_x.append(px(line["x"]))
    for line in lines["horizontal"]:
        if y_low < line["y"] < y_high:
            y_label(line["y"], right_first=False)
            marked_y.append(py(line["y"]))

    step = _step(x_high - x_low, 8)
    if trig and x_high - x_low < 40:
        step = math.pi / 2 if x_high - x_low <= 3 * math.pi else math.pi
    for value in _ticks(x_low, x_high, step):
        x = px(value)
        if x < _WIDTH + 0.05 and all(abs(x - other) > 0.45 for other in marked_x):
            x_label(value, False, 0 if trig else step, required=False)
    step = _step(y_high - y_low, 7)
    for value in _ticks(y_low, y_high, step):
        y = py(value)
        if y < _HEIGHT + 0.05 and all(abs(y - other) > 0.4 for other in marked_y):
            y_label(value, False, step, required=False)

    return {
        "axes": axes,
        "gaps": gaps,
        "asymptotes": asymptotes,
        "guides": guides,
        "curves": curves,
        "dots": dots,
        "holes": holes,
        "ticks": ticks,
        "labels": labels.items,
    }


def _holes(tree: Node, segments: list, px: Any, py: Any) -> list[Point]:
    """Đầu nét dừng giữa khung ở chỗ hàm không xác định thì vẽ chấm rỗng."""
    found: list[Point] = []
    for segment in segments:
        for x, y in (segment[0], segment[-1]):
            point = (px(x), py(y))
            inside = 0.05 < point[1] < _HEIGHT - 0.05
            if inside and evaluate(tree, round(x, 6)) is None:
                if all(math.dist(point, other) > 0.05 for other in found):
                    found.append(point)
    return found


def _clip_line(
    slope: float, intercept: float, xs: tuple[float, float], ys: tuple[float, float]
) -> list[Point] | None:
    low, high = sorted((y - intercept) / slope for y in ys)
    low, high = max(low, xs[0]), min(high, xs[1])
    if low >= high:
        return None
    return [(x, slope * x + intercept) for x in (low, high)]


# --- Bảng biến thiên ------------------------------------------------------------------------------


def table_context(figure: VariationTable) -> dict[str, Any]:
    data = compute_variation(figure)
    points, signs = data["points"], [i["sign"] for i in data["intervals"]]
    # Sách không kẻ cột cho phần ngoài tập xác định ở hai đầu (sqrt(x) bắt đầu từ 0).
    while signs and signs[0] is None:
        points, signs = points[1:], signs[1:]
    while signs and signs[-1] is None:
        points, signs = points[:-1], signs[:-1]

    line = []
    for i, point in enumerate(points):
        # "z" của tkz-tab kẻ vạch chấm xuyên qua số 0, sách Việt Nam chỉ ghi số 0.
        line.append({"0": "0", "||": "d", None: ""}[point["derivative"]])
        if i < len(signs):
            line.append({"+": "+", "-": "-", None: "h"}[signs[i]])

    entries, through = _value_entries(points, signs)
    cells = [s["tex"] for p in points for s in (p["left"], p["right"]) if s]
    texts = [p["x_tex"] for p in points] + cells
    tall = any(r"\frac" in t for t in texts)
    longest = max(len(t) for t in texts)
    return {
        "columns": Tex(", ".join(f"{{${p['x_tex']}$}}" for p in points)),
        "line": Tex(", ".join(line)),
        "values": Tex(", ".join(entries)),
        "through": [Tex(code) for code in through],
        # Bảng nhiều cột thì thu khoảng cách, không thì chữ quá nhỏ khi co vào slide.
        "spacing": 4.2 if longest >= 16 else 3.0 if len(points) <= 4 else 2.4,
        "x_height": 1.4 if tall else 1.0,
        "y_height": 3.0 if tall else 2.4,
    }


def _value_entries(points: list, signs: list) -> tuple[list[str], list[str]]:
    """Mã tkz-tab cho dòng y: + là trên, - là dưới, D là hai gạch, H là vùng gạch chéo."""
    entries: list[str] = []
    through: list[str] = []
    anchor = 0  # cột gần nhất có mũi tên đi ra, đánh số từ 1
    pending: list[tuple[int, str]] = []  # giá trị nằm giữa mũi tên (y' = 0 mà không đổi chiều)

    def cell(side: dict | None) -> str:
        return f"{{${side['tex']}$}}" if side else ""

    for i, point in enumerate(points):
        before = signs[i - 1] if i else None
        after = signs[i] if i < len(signs) else None
        top_left = "+" if before == "+" else "-"
        top_right = "-" if after == "+" else "+"
        left, right = cell(point["left"]), cell(point["right"])
        # Ở đầu bảng, ∞ không phải "điểm không xác định" nên không kẻ hai gạch.
        broken = not point["defined"] and point["x"] is not None

        if before and after and point["defined"] and top_left != top_right:
            entries.append("R/")
            pending.append((i + 1, left))
            continue
        if before and after:
            code = f"{top_left}/{left}"
            if broken:
                code = f"{top_left}D{top_right}/{left}/{right}"
        elif before:
            end = i == len(signs)
            suffix = ("D" if broken else "") + ("" if end else "H")
            code = f"{top_left}{suffix}/{left}"
        else:
            code = f"{'D' if broken else ''}{top_right}/{right}"
        entries.append(code)
        through += [rf"\tkzTabIma{{{anchor}}}{{{i + 1}}}{{{j}}}{value}" for j, value in pending]
        pending, anchor = [], i + 1
    return entries, through
