"""Đọc biểu thức hàm số AI hoặc giáo viên gửi lên.

Chuỗi được đọc thành cây bằng bộ phân tích tự viết (`parse_tree`), rồi mới đổi sang SymPy.
Không dùng `eval` hay `sympify` trên chuỗi thô vì cả hai chạy được code lạ.

Nút của cây: ("num", "1.5"), ("x",), ("pi",), ("e",), ("neg", a), (phép, a, b) với phép là
+ - * / ^, và (tên hàm, a).
"""

import math
import re
from typing import Any

from app.media.figures.renderer import FigureError

Node = tuple

MAX_LENGTH = 200
MAX_DEPTH = 20
MAX_EXPONENT = 20
MAX_NUMBER = 1e6
MAX_CONSTANT = 1e12
# Tích các số mũ lồng nhau, để (x^20)^20^... không thành đa thức bậc khổng lồ.
MAX_DEGREE = 100

TRIG = ("sin", "cos", "tan", "cot")
_FUNCTIONS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "cot": lambda u: math.cos(u) / math.sin(u),
    "sqrt": math.sqrt,
    "abs": abs,
    "ln": math.log,
    "log": math.log10,  # sách Việt Nam: log là lôgarit thập phân
    "exp": math.exp,
}
_TOKEN = re.compile(r"\s*(?:(\d+(?:[.,]\d+)?)|([A-Za-z]+)|(\*\*|[-+*/^()])|(\S))")


def format_number(value: float, digits: int = 2) -> str:
    """Số hiện trên hình: dấu phẩy thập phân, bỏ số 0 thừa."""
    text = f"{value:.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text == "-0" else text.replace(".", ",")


def _tokenize(text: str) -> list[tuple[str, str]]:
    tokens = []
    for number, word, operator, other in _TOKEN.findall(text.strip()):
        if other:
            raise FigureError(f"Biểu thức có ký tự không dùng được: «{other}».")
        if number:
            tokens.append(("num", number.replace(",", ".")))
        elif operator:
            tokens.append(("op", "^" if operator == "**" else operator))
        else:
            tokens.extend(_split_word(word))
    return tokens


def _split_word(word: str) -> list[tuple[str, str]]:
    """Tách chữ viết liền như "pix" hay "xsin"; chữ lạ thì từ chối."""
    tokens = []
    rest = word
    while rest:
        for name in (*_FUNCTIONS, "pi", "x", "e"):
            if rest.startswith(name):
                tokens.append(("func" if name in _FUNCTIONS else "name", name))
                rest = rest[len(name) :]
                break
        else:
            raise FigureError(
                f"Biểu thức có tên không dùng được: «{word}». Chỉ dùng biến x, hằng pi, e và các "
                "hàm sin, cos, tan, cot, sqrt, abs, ln, log, exp."
            )
    return tokens


class _Parser:
    """Đệ quy xuống: tổng → tích (kể cả nhân ẩn) → dấu âm → lũy thừa → nguyên tử."""

    def __init__(self, tokens: list[tuple[str, str]]) -> None:
        self.tokens = tokens
        self.position = 0
        self.depth = 0

    def peek(self) -> tuple[str, str]:
        return self.tokens[self.position] if self.position < len(self.tokens) else ("end", "")

    def take(self) -> tuple[str, str]:
        token = self.peek()
        self.position += 1
        return token

    def enter(self) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise FigureError("Biểu thức lồng quá nhiều tầng.")

    def sum(self) -> Node:
        node = self.product()
        while self.peek() in (("op", "+"), ("op", "-")):
            operator = self.take()[1]
            node = (operator, node, self.product())
        return node

    def product(self) -> Node:
        node = self.unary()
        while True:
            kind, value = self.peek()
            if (kind, value) in (("op", "*"), ("op", "/")):
                self.take()
                node = (value, node, self.unary())
            elif kind in ("num", "name", "func") or (kind, value) == ("op", "("):
                if kind == "num" and self.tokens[self.position - 1][0] == "num":
                    raise FigureError("Biểu thức có hai số đứng liền nhau.")
                node = ("*", node, self.power())
            else:
                return node

    def unary(self) -> Node:
        sign = self.peek()
        if sign not in (("op", "+"), ("op", "-")):
            return self.power()
        self.take()
        self.enter()
        node = self.unary()
        self.depth -= 1
        return ("neg", node) if sign[1] == "-" else node

    def power(self) -> Node:
        base = self.atom()
        if self.peek() != ("op", "^"):
            return base
        self.take()
        self.enter()
        exponent = self.unary()  # lũy thừa kết hợp phải, nhận cả số mũ âm
        self.depth -= 1
        return ("^", base, exponent)

    def atom(self) -> Node:
        kind, value = self.take()
        if kind == "num":
            if float(value) > MAX_NUMBER:
                raise FigureError("Số trong biểu thức không được lớn hơn 1000000.")
            return ("num", value)
        if kind == "name":
            return (value,)
        if kind == "func":
            if self.peek() != ("op", "("):
                raise FigureError(f"Sau {value} phải có dấu ngoặc, ví dụ {value}(x).")
            return (value, self.atom())
        if (kind, value) == ("op", "("):
            self.enter()
            node = self.sum()
            self.depth -= 1
            if self.take() != ("op", ")"):
                raise FigureError("Biểu thức thiếu dấu đóng ngoặc.")
            return node
        raise FigureError("Biểu thức viết chưa đúng hoặc còn thiếu.")


def parse_tree(text: str) -> Node:
    """Đọc và kiểm tra biểu thức, không đụng tới SymPy nên chạy được ngay lúc validate."""
    if len(text) > MAX_LENGTH:
        raise FigureError(f"Biểu thức dài quá {MAX_LENGTH} ký tự.")
    parser = _Parser(_tokenize(text))
    tree = parser.sum()
    if parser.peek()[0] != "end":
        raise FigureError("Biểu thức viết chưa đúng, kiểm tra lại dấu ngoặc và phép tính.")
    _check(tree)
    return tree


def has_x(node: Node) -> bool:
    return node[0] == "x" or any(isinstance(a, tuple) and has_x(a) for a in node[1:])


def _check(node: Node) -> int:
    """Chặn hằng số và số mũ quá lớn trước khi SymPy kịp tính. Trả bậc ước lượng của nút."""
    degrees = [_check(a) for a in node[1:] if isinstance(a, tuple)]
    if not has_x(node):
        value = evaluate(node, 0)
        if value is None or abs(value) > MAX_CONSTANT:
            raise FigureError("Biểu thức có hằng số quá lớn hoặc không xác định.")
        if node[0] != "^":
            return 0
    degree = 1 if node[0] == "x" else max(degrees, default=0)
    if node[0] == "*":
        degree = sum(degrees)
    if node[0] == "^":
        base, exponent = node[1], node[2]
        if not has_x(exponent):
            power = evaluate(exponent, 0)
            if power is None or abs(power) > MAX_EXPONENT:
                raise FigureError(f"Số mũ chỉ được từ -{MAX_EXPONENT} đến {MAX_EXPONENT}.")
            degree = math.ceil(degrees[0] * max(abs(power), 1))
        elif not has_x(base) and evaluate(base, 0) <= 0:
            raise FigureError("Cơ số của hàm mũ phải dương.")
    if degree > MAX_DEGREE:
        raise FigureError("Biểu thức có bậc quá lớn.")
    return degree


def evaluate(node: Node, x: float) -> float | None:
    """Giá trị thực tại x, None nếu không xác định hoặc tràn số."""
    try:
        value = _evaluate(node, x)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def _evaluate(node: Node, x: float) -> float:
    kind = node[0]
    if kind == "num":
        return float(node[1])
    if kind in ("x", "pi", "e"):
        return {"x": x, "pi": math.pi, "e": math.e}[kind]
    if kind == "neg":
        return -_evaluate(node[1], x)
    if kind in _FUNCTIONS:
        return _FUNCTIONS[kind](_evaluate(node[1], x))
    a, b = _evaluate(node[1], x), _evaluate(node[2], x)
    if kind == "^":
        return math.pow(a, b)  # cơ số âm, mũ không nguyên thì ValueError
    if kind == "/":
        return a / b
    return a + b if kind == "+" else a - b if kind == "-" else a * b


def domain_conditions(node: Node) -> list[tuple[str, Node]]:
    """Điều kiện xác định: ("nonzero" | "nonneg" | "positive", biểu thức con)."""
    found = [c for a in node[1:] if isinstance(a, tuple) for c in domain_conditions(a)]
    kind = node[0]
    if kind == "/":
        found.append(("nonzero", node[2]))
    elif kind == "sqrt":
        found.append(("nonneg", node[1]))
    elif kind in ("ln", "log"):
        found.append(("positive", node[1]))
    elif kind == "tan":
        found.append(("nonzero", ("cos", node[1])))
    elif kind == "cot":
        found.append(("nonzero", ("sin", node[1])))
    elif kind == "^":
        base, exponent = node[1], node[2]
        if has_x(exponent):
            if has_x(base):
                found.append(("positive", base))
        else:
            power = evaluate(exponent, 0)
            if power != round(power):
                found.append(("nonneg" if power > 0 else "positive", base))
            elif power < 0:
                found.append(("nonzero", base))
    return [(name, sub) for name, sub in found if has_x(sub)]


def to_sympy(node: Node, x: Any) -> Any:
    import sympy as sp

    kind = node[0]
    if kind == "num":
        return sp.Rational(node[1])  # số thập phân thành phân số để SymPy giải chính xác
    if kind in ("x", "pi", "e"):
        return {"x": x, "pi": sp.pi, "e": sp.E}[kind]
    args = [to_sympy(a, x) for a in node[1:]]
    if kind == "neg":
        return -args[0]
    if kind == "log":
        return sp.log(args[0]) / sp.log(10)
    if kind in _FUNCTIONS:
        name = {"abs": "Abs", "ln": "log"}.get(kind, kind)
        return getattr(sp, name)(args[0])
    a, b = args
    operators = {"+": a.__add__, "-": a.__sub__, "*": a.__mul__, "/": a.__truediv__, "^": a.__pow__}
    return operators[kind](b)


def parse_expression(text: str) -> Any:
    """Đổi chuỗi thành biểu thức SymPy theo danh sách phép toán cho phép.

    Chỉ dựng biểu thức; mọi phép tính SymPy (đạo hàm, giải, giới hạn) phải chạy trong tiến
    trình riêng của functions.py vì có thể treo.
    """
    import sympy as sp

    return to_sympy(parse_tree(text), sp.Symbol("x", real=True))
