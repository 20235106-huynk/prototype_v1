"""Kiểm tra phần tách ký hiệu LaTeX và phát hiện thiếu điều kiện xác định của gói Toán."""

import pytest
from lecture_packs.math.hooks import (
    extract_formula_symbols,
    extract_legend_symbols,
    formula_needs_condition,
    text_mentions_condition,
)

from app.media.slide_spec import FormulaSymbol, SlideSpec
from app.ports import Chapter, PackContext, SourceText
from app.ports.registry import installed


@pytest.mark.parametrize(
    ("latex", "expected"),
    [
        ("S = \\pi r^2", ["S", "r"]),
        ("y = ax^2 + bx + c", ["y", "a", "x", "b", "c"]),
        ("\\Delta = b^2 - 4ac", ["\\Delta", "b", "a", "c"]),
        ("\\sin^2 \\alpha + \\cos^2 \\alpha = 1", ["\\alpha"]),
        ("v_{tb} = \\frac{s}{t}", ["v", "s", "t"]),
        ("S_{ABC} = \\frac{1}{2} AB \\cdot h", ["S", "AB", "h"]),
        ("y = \\log_2 (x - 1) + \\ln x", ["y", "x"]),
        ("A = P e^{rt}", ["A", "P", "r", "t"]),
        ("V = \\frac{4}{3}\\pi R^3 \\text{ (đơn vị: cm}^3\\text{)}", ["V", "R"]),
        ("\\varphi = \\omega t + \\phi_0", ["\\phi", "\\omega", "t"]),
        ("d = \\sqrt{(x_2 - x_1)^2 + (y_2 - y_1)^2}", ["d", "x", "y"]),
        ("\\overrightarrow{AB} + \\overrightarrow{BC} = \\overrightarrow{AC}", ["AB", "BC", "AC"]),
        ("x \\in \\mathbb{R},\\; f(x) = \\operatorname{sgn}(x)", ["x", "f"]),
    ],
)
def test_extract_formula_symbols(latex: str, expected: list[str]):
    assert extract_formula_symbols(latex) == expected


@pytest.mark.parametrize(
    ("raw_symbols", "expected"),
    [
        (["a, b, c"], {"a", "b", "c"}),
        (["$s$", "$t$ (t > 0)"], {"s", "t"}),
        (["v_{tb}", "S_{ABC}", "AB"], {"v", "S", "AB"}),
        (["\\Delta", "α", "\\varphi"], {"\\Delta", "\\alpha", "\\phi"}),
        (["a; b và c (a ≠ 0)"], {"a", "b", "c"}),
    ],
)
def test_extract_legend_symbols(raw_symbols: list[str], expected: set[str]):
    items = [FormulaSymbol(symbol=s, meaning="giải nghĩa") for s in raw_symbols]
    assert extract_legend_symbols(items) == expected


@pytest.mark.parametrize(
    ("latex", "needs"),
    [
        ("y = \\frac{1}{x - 2}", True),
        ("y = \\dfrac{2x + 1}{\\sqrt{x}}", True),
        ("y = \\sqrt{x + 3}", True),
        ("y = \\sqrt[4]{2x - 1}", True),
        ("y = \\log_2 (x - 1)", True),
        ("y = \\ln x", True),
        ("y = \\log_a 5", True),
        ("S = \\frac{1}{2} a h", False),
        ("x = \\sqrt{2}", False),
        ("y = \\sqrt[3]{x - 1}", False),
        ("k = \\ln 2", False),
        ("y = \\frac{\\{x\\}}{2}", False),
        ("y = \\frac{\\left\\{x\\right.}{x}", True),
        ("y = ax^2 + bx + c", False),
    ],
)
def test_formula_needs_condition(latex: str, needs: bool):
    assert bool(formula_needs_condition(latex)) is needs


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Điều kiện: x ≠ 2", True),
        ("Tập xác định $D = \\mathbb{R} \\setminus \\{1\\}$", True),
        ("Chỉ xét $x \\ge 0$", True),
        ("y = \\frac{1}{x - 2}, x \\neq 2", True),
        ("Với x > 1", True),
        ("A -> B => C", False),
        ("Hàm số bậc hai có đồ thị là parabol", False),
    ],
)
def test_text_mentions_condition(text: str, expected: bool):
    assert text_mentions_condition(text) is expected


def test_at_most_one_condition_issue_per_slide():
    slide = SlideSpec(
        slide_number=1,
        title="Hàm chứa căn và mẫu",
        formula_latex="y = \\frac{\\sqrt{x + 1}}{x - 2} + \\ln x",
    )
    hooks = installed().subjects["math"].hooks
    issues = hooks.after_chapter(
        PackContext(title="Hàm số", lesson_type_id="new_lesson"),
        Chapter(index=1, title="Kiến thức mới", activity="knowledge", minutes=15),
        [slide],
        SourceText("Nội dung bài"),
    )
    assert len(issues) == 1
    assert issues[0].index == 0 and "điều kiện" in issues[0].message.lower()
