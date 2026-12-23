"""Phần tính cho đồ thị hàm số và bảng biến thiên. Cả hai dùng chung kết quả của SymPy.

SymPy có thể treo hoặc ngốn bộ nhớ mà thread thì không dừng được, nên mọi phép tính SymPy chạy
ở tiến trình con (`python -m app.media.figures.functions`) và bị giết khi quá giờ.
Các hàm `compute_*` chặn luồng gọi: trong code async phải gọi qua `asyncio.to_thread`.
"""

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

from app.media.figures.expression import (
    TRIG,
    Node,
    domain_conditions,
    evaluate,
    format_number,
    has_x,
    parse_tree,
    to_sympy,
)
from app.media.figures.renderer import FigureError
from app.media.figures.spec import FunctionGraph, VariationTable

SYMPY_TIMEOUT_SECONDS = 10
_MEMORY_LIMIT = 1024**3
_API_ROOT = Path(__file__).resolve().parents[3]
_SAMPLES = 400
_MAX_TABLE_POINTS = 6
_TOO_HARD = "Không giải được chính xác hàm số này, hãy dùng biểu thức đơn giản hơn."


# --- Gọi tiến trình con -------------------------------------------------------------------------


def _run_sympy(request: dict[str, Any]) -> Any:
    try:
        done = subprocess.run(
            [sys.executable, "-m", "app.media.figures.functions"],
            input=json.dumps(request),
            capture_output=True,
            text=True,
            cwd=_API_ROOT,
            env={},  # không mang khóa bí mật của ứng dụng sang
            timeout=SYMPY_TIMEOUT_SECONDS,  # quá giờ thì run() tự giết tiến trình con
        )
    except subprocess.TimeoutExpired as error:
        raise FigureError("Biểu thức quá phức tạp, tính quá lâu.") from error
    try:
        reply = json.loads(done.stdout)
    except ValueError as error:
        raise FigureError(_TOO_HARD) from error
    if "error" in reply:
        raise FigureError(reply["error"])
    return reply["result"]


# --- Đồ thị ---------------------------------------------------------------------------------------


def compute_graph(figure: FunctionGraph) -> dict[str, Any]:
    """Số liệu vẽ đồ thị (PGFPlots chỉ việc nối từng đoạn).

    Khóa trả về:
    - x_min, x_max, y_min, y_max: cửa sổ vẽ.
    - segments: các nét liền, mỗi nét là list [x, y] nằm trong cửa sổ; giữa hai nét là chỗ ngắt.
    - extrema: [{type: "max"|"min", x, y, x_label, y_label}].
    - asymptotes: {vertical: [{x, label}], horizontal: [{y, label}],
      oblique: [{slope, intercept}]}.
    """
    tree = parse_tree(figure.expression)
    low, high = figure.x_min, figure.x_max
    solved = _run_sympy(
        {"task": "graph", "expression": figure.expression, "x_min": low, "x_max": high}
    )
    breaks = _break_points(tree, low, high)
    vertical = [b for b in breaks if _is_pole(tree, b)]
    runs = _sample(tree, low, high, breaks, vertical)
    if not runs:
        raise FigureError("Hàm số không xác định trong khoảng x đã chọn.")
    extrema = [e for x in solved["critical"] if (e := _extremum(tree, x, low, high))]
    y_min, y_max = _y_window(runs, extrema, solved["horizontal"], bool(vertical))
    return {
        "x_min": low,
        "x_max": high,
        "y_min": y_min,
        "y_max": y_max,
        "segments": [s for run in runs for s in _clip(run, y_min, y_max)],
        "extrema": extrema,
        "asymptotes": {
            "vertical": [{"x": b, "label": format_number(b)} for b in vertical],
            "horizontal": [{"y": y, "label": format_number(y)} for y in solved["horizontal"]],
            "oblique": solved["oblique"],
        },
    }


def _bisect(tree: Node, a: float, b: float) -> float:
    positive = evaluate(tree, a) > 0
    for _ in range(60):
        middle = (a + b) / 2
        value = evaluate(tree, middle)
        if value is None:
            break
        if (value > 0) == positive:
            a = middle
        else:
            b = middle
    return (a + b) / 2


def _closest_to_zero(tree: Node, a: float, b: float) -> float:
    """Tìm nghiệm bội chẵn như (x-1)^2: không đổi dấu nên phải dò cực tiểu của trị tuyệt đối."""

    def size(t: float) -> float:
        value = evaluate(tree, t)
        return math.inf if value is None else abs(value)

    for _ in range(80):
        third = (b - a) / 3
        if size(a + third) < size(b - third):
            b -= third
        else:
            a += third
    return (a + b) / 2


def _zeros(tree: Node, low: float, high: float) -> list[float]:
    step = (high - low) / 2000
    points = [low + i * step for i in range(2001)]
    values = [evaluate(tree, t) for t in points]
    found = []
    for i, value in enumerate(values):
        if value is None:
            continue
        if value == 0:
            found.append(points[i])
            continue
        before = values[i - 1] if i else None
        after = values[i + 1] if i < 2000 else None
        if after is not None and value * after < 0:
            found.append(_bisect(tree, points[i], points[i + 1]))
        neighbours = [v for v in (before, after) if v is not None]
        if all(v * value > 0 and abs(value) <= abs(v) for v in neighbours):
            candidate = _closest_to_zero(tree, max(low, points[i] - step), points[i] + step)
            at_candidate = evaluate(tree, candidate)
            if at_candidate is not None and abs(at_candidate) < 1e-9:
                found.append(candidate)
    return found


def _break_points(tree: Node, low: float, high: float) -> list[float]:
    """Chỗ mẫu số, biểu thức dưới căn hoặc trong lôgarit bằng 0 — nét có thể đứt ở đó."""
    found: list[float] = []
    for _, sub in domain_conditions(tree):
        for zero in _zeros(sub, low, high):
            # Làm tròn để nghiệm đẹp (0, 1, -2,5) đúng tuyệt đối, không lệch vì dò số.
            rounded = round(zero, 6)
            exact = evaluate(sub, rounded)
            found.append(rounded if exact is not None and abs(exact) < 1e-12 else zero)
    unique: list[float] = []
    for value in sorted(found):
        if not unique or value - unique[-1] > 1e-6:
            unique.append(value)
    return unique


def _is_pole(tree: Node, point: float) -> bool:
    """Tiệm cận đứng: càng gần điểm thì |y| càng lớn đều."""
    for side in (-1, 1):
        values = [evaluate(tree, point + side * d) for d in (1e-4, 1e-7, 1e-10)]
        if any(v is None for v in values):
            continue
        far, near, nearest = (abs(v) for v in values)
        if near - far > 1 and nearest - near > 1:
            return True
    return False


def _sample(
    tree: Node, low: float, high: float, breaks: list[float], vertical: list[float]
) -> list[list[tuple[float, float]]]:
    """Lấy mẫu từng khoảng giữa hai điểm ngắt, dồn dày về hai đầu."""
    edges = [low, *(b for b in breaks if low < b < high), high]
    runs: list[list[tuple[float, float]]] = []
    for a, b in zip(edges, edges[1:], strict=False):
        width = b - a
        count = max(20, round(_SAMPLES * width / (high - low)))
        points = {a + width * i / count for i in range(1, count)}
        for k in range(1, 40):
            points.update((a + width * 2**-k / count, b - width * 2**-k / count))
        points.update(t for t in (a, b) if t not in vertical and (t in (low, high) or _on(tree, t)))
        run: list[tuple[float, float]] = []
        for t in sorted(points):
            value = evaluate(tree, t)
            if value is None:
                runs.append(run)
                run = []
            else:
                run.append((t, value))
        runs.append(run)
    return [run for run in runs if len(run) > 1]


def _on(tree: Node, point: float) -> bool:
    """Điểm ngắt thuộc đồ thị (như x = 0 của sqrt(x)), không phải lỗ thủng như (x^2-1)/(x-1)."""
    return evaluate(tree, point) is not None


def _extremum(tree: Node, x: float, low: float, high: float) -> dict[str, Any] | None:
    h = 1e-5 * max(1.0, abs(x))
    if not low + h < x < high - h:
        return None
    before, value, after = (evaluate(tree, t) for t in (x - h, x, x + h))
    if before is None or value is None or after is None:
        return None
    if value > before and value > after:
        kind = "max"
    elif value < before and value < after:
        kind = "min"
    else:
        return None
    return {
        "type": kind,
        "x": x,
        "y": value,
        "x_label": format_number(x),
        "y_label": format_number(value),
    }


def _y_window(
    runs: list, extrema: list, horizontal: list[float], has_pole: bool
) -> tuple[float, float]:
    """Có tiệm cận đứng thì bỏ đuôi chạy ra vô cực, giữ cực trị và tiệm cận ngang trong khung."""
    values = sorted(y for run in runs for _, y in run)
    low, high = values[0], values[-1]
    if has_pole:
        # Lấy mẫu dồn về hai đầu nên dùng các điểm cách đều theo x để đo, rồi bỏ 5% mỗi phía.
        even = sorted(y for run in runs for _, y in run[39:-39] or run)
        low, high = even[len(even) // 20], even[-1 - len(even) // 20]
        keep = [e["y"] for e in extrema] + horizontal
        low, high = min([low, *keep]), max([high, *keep])
        margin = 0.5 * max(high - low, 2.0)
    else:
        margin = 0.08 * (high - low) or 1.0
    return low - margin, high + margin


def _clip(run: list, y_min: float, y_max: float) -> list[list[list[float]]]:
    """Cắt nét ở mép cửa sổ; PGFPlots lỗi với số quá lớn."""
    pieces: list[list[list[float]]] = [[]]

    def add(x: float, y: float) -> None:
        pieces[-1].append([x, y])  # không làm tròn: hàm giá trị rất nhỏ sẽ thành bậc thang

    def cross(a: tuple, b: tuple, edge: float) -> None:
        add(a[0] + (b[0] - a[0]) * (edge - a[1]) / (b[1] - a[1]), edge)

    previous = None
    for point in run:
        inside = y_min <= point[1] <= y_max
        if previous:
            was_inside = y_min <= previous[1] <= y_max
            edges = sorted(
                (e for e in (y_min, y_max) if (previous[1] - e) * (point[1] - e) < 0),
                reverse=point[1] < previous[1],
            )
            for edge in edges:
                cross(previous, point, edge)
            if not inside and (was_inside or len(edges) == 2):
                pieces.append([])
        if inside:
            add(*point)
        previous = point
    return [p for p in pieces if len(p) > 1]


# --- Bảng biến thiên ------------------------------------------------------------------------------


def compute_variation(figure: VariationTable) -> dict[str, Any]:
    """Số liệu bảng biến thiên (tkz-tab). SymPy không giải được thì từ chối.

    Khóa trả về:
    - points: các cột mốc từ -∞ đến +∞, mỗi mốc là
      {x, x_tex, derivative: "0" | "||" | None, defined, left, right}. `x` là None ở vô cực.
      `left`/`right` là giá trị (hoặc giới hạn) của y bên trái/phải mốc: {value, tex} hoặc None
      nếu phía đó ngoài tập xác định; `value` là None khi giới hạn vô cực.
    - intervals: giữa hai mốc liền nhau (ít hơn points một phần tử),
      {sign: "+" | "-" | None}; None là khoảng ngoài tập xác định.
    `x_tex` và `tex` là mã LaTeX do SymPy sinh, chèn thẳng vào chế độ toán.
    """
    parse_tree(figure.expression)
    return _run_sympy({"task": "variation", "expression": figure.expression})


# --- Chạy trong tiến trình con --------------------------------------------------------------------


def _tex(value: Any) -> str:
    import sympy as sp

    if value == sp.oo:
        return r"+\infty"
    if value == -sp.oo:
        return r"-\infty"
    text = sp.latex(value, ln_notation=True)
    if value.has(sp.CRootOf) or len(text) > 40:
        return format_number(float(value)).replace(",", "{,}")
    return text


def _limit(f: Any, x: Any, end: Any, direction: str = "+") -> Any:
    """SymPy tính sai giới hạn mũ tại -∞ (limit(2**x, x, -oo) ra +∞), nên đổi biến x thành -x."""
    import sympy as sp

    if end == -sp.oo:
        return sp.limit(f.subs(x, -x), x, sp.oo)
    return sp.limit(f, x, end, direction)


def _number(value: Any) -> dict[str, Any]:
    """Giá trị của một ô. Vô định hoặc số phức thì không lập bảng."""
    import sympy as sp

    if value in (sp.oo, -sp.oo):
        return {"value": None, "tex": _tex(value)}
    if not value.has(sp.CRootOf):
        value = sp.simplify(value)
    number = value.evalf()
    if not number.is_real or not number.is_finite:
        raise FigureError(_TOO_HARD)
    return {"value": float(number), "tex": _tex(value)}


def _finite_set(solutions: Any) -> list:
    import sympy as sp

    if solutions == sp.S.EmptySet:
        return []
    if not isinstance(solutions, sp.FiniteSet):
        raise FigureError(_TOO_HARD)
    return sorted(solutions, key=float)


def _roots(derivative: Any, x: Any, within: Any) -> list:
    """Nghiệm đạo hàm. Đa thức thì dùng real_roots: solveset trả căn thức số phức cho bậc 3."""
    import sympy as sp

    numerator, denominator = derivative.as_numer_denom()
    if not numerator.is_polynomial(x) or not all(
        c.is_rational for c in sp.Poly(numerator, x).coeffs()
    ):
        return _finite_set(sp.solveset(derivative, x, within))
    roots = {
        root
        for factor, _ in sp.Poly(numerator, x).factor_list()[1]
        for root in factor.real_roots(radicals=factor.degree() <= 2)
        if within.contains(root) == sp.true and denominator.subs(x, root).evalf() != 0
    }
    return sorted(roots, key=float)


def _abs_zeros(f: Any, x: Any, within: Any) -> list:
    import sympy as sp

    return sorted(
        {z for a in f.atoms(sp.Abs) for z in _finite_set(sp.solveset(a.args[0], x, within))},
        key=float,
    )


def _without_abs(f: Any, x: Any, middle: Any) -> Any:
    """Bỏ dấu trị tuyệt đối trên một khoảng mà biểu thức bên trong không đổi dấu."""
    import sympy as sp

    return f.replace(sp.Abs, lambda u: u if u.subs(x, middle).evalf() >= 0 else -u)


def _middle(a: Any, b: Any) -> Any:
    import sympy as sp

    if a == -sp.oo:
        return sp.Integer(0) if b == sp.oo else sp.floor(b) - 1
    if b == sp.oo:
        return sp.ceiling(a) + 1
    return sp.Rational(str((a.evalf(30) + b.evalf(30)) / 2))


def _critical(f: Any, x: Any, a: Any, b: Any) -> tuple[Any, Any, list]:
    """Trên khoảng (a, b) không chứa chỗ gãy: (hàm đã bỏ abs, đạo hàm, nghiệm đạo hàm)."""
    import sympy as sp

    middle = _middle(a, b)
    piece = _without_abs(f, x, middle)
    derivative = sp.together(sp.diff(piece, x))
    if sp.simplify(derivative) == 0:
        raise FigureError("Hàm số không đổi trên một khoảng nên không lập bảng biến thiên.")
    return piece, derivative, _roots(derivative, x, sp.Interval.open(a, b))


def _solve_variation(tree: Node) -> dict[str, Any]:
    import sympy as sp

    def uses_trig(node: Node) -> bool:
        if node[0] in TRIG and has_x(node):
            return True
        return any(isinstance(a, tuple) and uses_trig(a) for a in node[1:])

    if uses_trig(tree):
        raise FigureError("Chưa lập được bảng biến thiên cho hàm lượng giác (vô số khoảng).")
    x = sp.Symbol("x", real=True)
    f = to_sympy(tree, x)

    domain = sp.S.Reals
    for name, sub in domain_conditions(tree):
        g = to_sympy(sub, x)
        if name == "nonzero":
            domain -= sp.FiniteSet(*_finite_set(sp.solveset(g, x, sp.S.Reals)))
        else:
            relation = g >= 0 if name == "nonneg" else g > 0
            domain = domain.intersect(sp.solveset(relation, x, sp.S.Reals))
    pieces = domain.args if isinstance(domain, sp.Union) else (domain,)
    if not all(isinstance(p, sp.Interval) for p in pieces):
        raise FigureError(_TOO_HARD)
    pieces = sorted(pieces, key=lambda p: -math.inf if p.start == -sp.oo else float(p.start))

    # Mỗi đoạn con đơn điệu: (đầu, cuối, hàm đã bỏ abs, đạo hàm).
    parts = []
    for piece in pieces:
        cuts = [piece.start, *_abs_zeros(f, x, sp.Interval.open(piece.start, piece.end)), piece.end]
        for a, b in zip(cuts, cuts[1:], strict=False):
            g, derivative, roots = _critical(f, x, a, b)
            marks = [a, *roots, b]
            parts += [(s, t, g, derivative) for s, t in zip(marks, marks[1:], strict=False)]
        if len(parts) > _MAX_TABLE_POINTS + 1:
            raise FigureError("Hàm số có quá nhiều mốc để lập bảng biến thiên.")

    marks = {-sp.oo, sp.oo} | {end for part in parts for end in part[:2]}
    marks = sorted(marks, key=lambda m: float(m))
    if len(marks) > _MAX_TABLE_POINTS + 2:
        raise FigureError("Hàm số có quá nhiều mốc để lập bảng biến thiên.")

    points = []
    for mark in marks:
        infinite = mark in (-sp.oo, sp.oo)
        defined = not infinite and bool(domain.contains(mark))
        sides: dict[str, Any] = {"left": None, "right": None}
        slopes = []
        for start, end, g, derivative in parts:
            for side, edge, direction in (("left", end, "-"), ("right", start, "+")):
                if edge != mark:
                    continue
                if defined:
                    sides[side] = _number(g.subs(x, mark))
                    slopes.append(sp.limit(derivative, x, mark, direction))
                else:
                    sides[side] = _number(_limit(g, x, mark, direction))
        mark_derivative = None
        if not infinite:
            if not defined:
                mark_derivative = "||" if domain.closure.contains(mark) else None
            elif all(sp.simplify(s) == 0 for s in slopes):
                mark_derivative = "0"
            elif len(set(slopes)) > 1 or not all(s.is_finite for s in slopes):
                mark_derivative = "||"
        points.append(
            {
                "x": None if infinite else float(mark),
                "x_tex": _tex(mark),
                "derivative": mark_derivative,
                "defined": defined,
                **sides,
            }
        )

    intervals = []
    for a, b in zip(marks, marks[1:], strict=False):
        sign = None
        for start, end, _, derivative in parts:
            if start == a and end == b:
                value = derivative.subs(x, _middle(a, b)).evalf()
                if not value.is_real or value == 0:
                    raise FigureError(_TOO_HARD)
                sign = "+" if value > 0 else "-"
        intervals.append({"sign": sign})
    return {"points": points, "intervals": intervals}


def _solve_graph(tree: Node, low: float, high: float) -> dict[str, Any]:
    """Nghiệm đạo hàm trong khoảng vẽ và tiệm cận ngang, xiên. Không giải được thì bỏ trống."""
    import sympy as sp

    x = sp.Symbol("x", real=True)
    f = to_sympy(tree, x)
    critical: list[float] = []
    try:
        ends = [sp.Rational(str(low)), sp.Rational(str(high))]
        cuts = [ends[0], *_abs_zeros(f, x, sp.Interval.open(*ends)), ends[1]]
        for a, b in zip(cuts, cuts[1:], strict=False):
            critical += [float(r) for r in _critical(f, x, a, b)[2]]
        critical += [float(c) for c in cuts[1:-1]]
    except (FigureError, NotImplementedError, TypeError, ValueError):
        critical = []

    horizontal: list[float] = []
    oblique: list[dict[str, float]] = []
    periodic = any(a.has(x) for a in f.atoms(sp.sin, sp.cos, sp.tan, sp.cot))
    for end, probe in ((-sp.oo, -1e6), (sp.oo, 1e6)):
        # Hàm không xác định về phía này (sqrt(x) khi x âm) thì không có tiệm cận.
        if periodic or not f.subs(x, sp.Rational(int(probe))).evalf(5).is_real:
            continue
        try:
            g = _without_abs(f, x, sp.Integer(int(probe)))
            limit = _limit(g, x, end)
            if limit.is_real and limit.is_finite:
                if float(limit) not in horizontal:
                    horizontal.append(float(limit))
                continue
            slope = _limit(g / x, x, end)
            if not (slope.is_real and slope.is_finite) or slope == 0:
                continue
            intercept = _limit(g - slope * x, x, end)
            curved = sp.simplify(g - slope * x) != intercept  # đường thẳng thì không tính
            if intercept.is_real and intercept.is_finite and curved:
                line = {"slope": float(slope), "intercept": float(intercept)}
                if line not in oblique:
                    oblique.append(line)
        except (NotImplementedError, TypeError, ValueError):
            continue
    return {
        "critical": sorted(set(critical))[:12],
        "horizontal": horizontal,
        "oblique": oblique,
    }


def _worker_main() -> None:
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (_MEMORY_LIMIT, _MEMORY_LIMIT))
    request = json.load(sys.stdin)
    try:
        tree = parse_tree(request["expression"])
        if request["task"] == "graph":
            result = _solve_graph(tree, request["x_min"], request["x_max"])
        else:
            result = _solve_variation(tree)
        reply = {"result": result}
    except FigureError as error:
        reply = {"error": str(error)}
    except Exception:  # SymPy ném đủ loại lỗi với hàm nó không giải được
        reply = {"error": _TOO_HARD}
    json.dump(reply, sys.stdout)


if __name__ == "__main__":
    _worker_main()
