"""Test thông số hình khoa học (spec/04 mục 6)."""

import asyncio
import json
import math
import os
import time
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from app.domains.lectures.composer import ChapterSlidesDraft
from app.media.figures import Figure, FigureError, figure_file_name, functions
from app.media.figures.expression import evaluate, parse_expression, parse_tree
from app.media.figures.functions import compute_graph, compute_variation
from app.media.figures.renderer import escape_latex
from app.media.figures.spec import FunctionGraph, VariationTable
from app.media.slide_spec import SlideSpec

INCLINE = {
    "kind": "force_diagram",
    "scene": "inclined_plane",
    "angle_degrees": 30,
    "mass_kg": 4,
    "friction": {"static": 0.4, "kinetic": 0.3},
}

VALID_FIGURES = [
    {"kind": "function_graph", "expression": "x^3 - 3*x + 1", "x_min": -3, "x_max": 3},
    {"kind": "variation_table", "expression": "x^3 - 3*x + 1"},
    {
        "kind": "geometry_2d",
        "points": [
            {"name": "A", "x": 0, "y": 3},
            {"name": "B", "x": -2, "y": 0},
            {"name": "C", "x": 3, "y": 0},
        ],
        "constructions": [{"type": "altitude", "vertex": "A"}, {"type": "circumcircle"}],
    },
    {"kind": "solid_geometry", "solid": "square_pyramid", "vertex_names": list("SABCD")},
    {"kind": "data_chart", "chart_type": "bar", "labels": ["2024", "2025"], "values": [3, 5]},
    INCLINE,
    {
        "kind": "lens_ray",
        "lens": "converging",
        "focal_length": 2,
        "object_distance": 3,
        "object_height": 1,
    },
    {
        "kind": "circuit",
        "loop": [
            {"type": "source", "label": "12 V"},
            {"branches": [[{"type": "resistor", "label": "R1"}], [{"type": "lamp"}]]},
        ],
    },
    {"kind": "molecule", "name": "aspirin"},
    {"kind": "periodic_table", "highlighted": ["Na", "Cl"]},
]


@pytest.mark.parametrize("data", VALID_FIGURES, ids=lambda d: d["kind"])
def test_slide_keeps_figure_after_saving(data):
    slide = SlideSpec(slide_number=1, title="Bài", figure=data, image_source="drawn")

    assert SlideSpec.model_validate_json(slide.model_dump_json()) == slide
    assert slide.figure.kind == data["kind"]


def test_old_slide_without_figure_still_loads():
    assert SlideSpec.model_validate({"slide_number": 1, "title": "Bài cũ"}).figure is None


@pytest.mark.parametrize(
    "bad",
    [
        {"kind": "cell_diagram"},
        {**INCLINE, "angle_degrees": 120},
        {**INCLINE, "mass_kg": float("inf")},
        {**INCLINE, "tikz": "\\input{/etc/hostname}"},
    ],
    ids=["unknown_kind", "angle", "infinity", "extra_field"],
)
def test_rejects_bad_figure(bad):
    with pytest.raises(ValidationError):
        TypeAdapter(Figure).validate_python(bad)


def test_ai_prompt_does_not_offer_figures_yet():
    # Bộ vẽ chưa có. PR-PIPE-14 đưa figure vào prompt thì đổi test này.
    schema = json.dumps(ChapterSlidesDraft.model_json_schema())

    assert "figure" not in schema


# --- Biểu thức và nhãn ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "__import__('os')",
        "9**9**9",
        "9^9^9",
        "x^21",
        "((10^6)^20)^20",
        "(10^6)^3 x",
        "((x^20)^20)^20",
        "1000001x",
        "x.__class__",
        "os",
        "y+1",
        "(" * 21 + "x" + ")" * 21,
        "-" * 30 + "x",
        "1+" * 100 + "x",
        "x +",
        "(x",
        "2 3",
        "sin x",
        "1/0",
        "sqrt(-1)",
        "(-2)^x",
        "",
    ],
)
def test_rejects_dangerous_or_broken_expression(text):
    with pytest.raises(FigureError):
        parse_tree(text)
    with pytest.raises(ValidationError):
        VariationTable(kind="variation_table", expression=text or " ")


@pytest.mark.parametrize(
    ("text", "x", "value"),
    [
        ("2x", 3, 6),
        ("3(x+1)", 1, 6),
        ("(x+1)(x-1)", 3, 8),
        ("-x^2", 3, -9),
        ("2^-x", 1, 0.5),
        ("x**2", 3, 9),
        ("0,5x", 4, 2),
        ("2pix", 1, 2 * math.pi),
        ("ln(e^x)", 2, 2),
        ("log(x)", 100, 2),
    ],
)
def test_reads_textbook_notation(text, x, value):
    assert evaluate(parse_tree(text), x) == pytest.approx(value)


def test_parse_expression_returns_sympy_expression():
    expression = parse_expression("x^3 - 3x + 1")

    assert str(expression) == "x**3 - 3*x + 1"


def test_latex_label_only_shows_as_text():
    assert escape_latex(r"\input{/etc/hostname}") == r"\textbackslash{}input\{/etc/hostname\}"
    assert escape_latex("50% & $a_1^2 #~") == (
        r"50\% \& \$a\_1\textasciicircum{}2 \#\textasciitilde{}"
    )
    # Dòng trống trong LaTeX là ngắt đoạn, làm hỏng mẫu.
    assert escape_latex("Lực\n\nkéo") == "Lực kéo"


def test_file_name_changes_with_figure_and_renderer_version(monkeypatch):
    figure = VariationTable(kind="variation_table", expression="x^2")
    name = figure_file_name(figure)

    assert name == figure_file_name(figure.model_copy()) and name.endswith(".png")
    assert name != figure_file_name(VariationTable(kind="variation_table", expression="x^3"))
    monkeypatch.setattr("app.media.figures.renderer.RENDERER_VERSION", 2)
    assert name != figure_file_name(figure)


@pytest.mark.parametrize(("x_min", "x_max"), [(2, 2), (3, -3), (-5000, 1)])
def test_rejects_bad_graph_range(x_min, x_max):
    with pytest.raises(ValidationError):
        FunctionGraph(kind="function_graph", expression="x", x_min=x_min, x_max=x_max)


# --- Đồ thị ---------------------------------------------------------------------------------------


def graph(expression, x_min=-5, x_max=5):
    return compute_graph(
        FunctionGraph(kind="function_graph", expression=expression, x_min=x_min, x_max=x_max)
    )


def points_of(data):
    return [p for segment in data["segments"] for p in segment]


def test_cubic_extrema():
    data = graph("x^3 - 3x + 1", -3, 3)

    assert [(e["type"], e["x"], e["y"]) for e in data["extrema"]] == [
        ("max", -1, 3),
        ("min", 1, -1),
    ]
    assert len(data["segments"]) == 1
    assert data["segments"][0][0] == [-3, -17] and data["segments"][0][-1] == [3, 19]


@pytest.mark.parametrize(
    ("expression", "pole", "level"),
    [("1/x", 0, 0), ("(x+1)/(x-1)", 1, 1), ("1/(x-sqrt(2))", math.sqrt(2), 0)],
)
def test_no_line_crosses_vertical_asymptote(expression, pole, level):
    data = graph(expression)

    assert len(data["segments"]) == 2
    for segment in data["segments"]:
        assert all(x < pole for x, _ in segment) or all(x > pole for x, _ in segment)
    assert [a["x"] for a in data["asymptotes"]["vertical"]] == [pytest.approx(pole)]
    assert [a["y"] for a in data["asymptotes"]["horizontal"]] == [level]
    assert -20 < data["y_min"] < level < data["y_max"] < 20
    assert all(data["y_min"] <= y <= data["y_max"] for _, y in points_of(data))


@pytest.mark.parametrize(
    ("expression", "poles"),
    [("tan(x)", 4), ("1/(x^2-4)", 2), ("(x-1)^-2", 1), ("ln(x)", 1)],
)
def test_finds_every_vertical_asymptote(expression, poles):
    assert len(graph(expression)["asymptotes"]["vertical"]) == poles


def test_oblique_asymptote():
    lines = graph("(x^2+x+1)/(x+1)")["asymptotes"]["oblique"]

    assert lines == [{"slope": 1, "intercept": 0}]


def test_square_root_starts_at_zero():
    data = graph("sqrt(x)")

    assert data["segments"][0][0] == [0, 0]
    assert min(x for x, _ in points_of(data)) == 0
    assert data["asymptotes"] == {"vertical": [], "horizontal": [], "oblique": []}


def test_hole_breaks_line_without_asymptote():
    data = graph("(x^2-1)/(x-1)")

    assert len(data["segments"]) == 2 and data["asymptotes"]["vertical"] == []


def test_rejects_function_undefined_on_range():
    with pytest.raises(FigureError, match="không xác định"):
        graph("sqrt(x)", -5, -1)


# --- Bảng biến thiên ------------------------------------------------------------------------------


def table(expression):
    data = compute_variation(VariationTable(kind="variation_table", expression=expression))
    columns = [
        (
            p["x"],
            p["derivative"],
            p["left"] and p["left"]["value"],
            p["right"] and p["right"]["value"],
        )
        for p in data["points"]
    ]
    return columns, [i["sign"] for i in data["intervals"]], data


def test_cubic_table():
    columns, signs, data = table("x^3 - 3x + 1")

    assert [c[0] for c in columns] == [None, -1, 1, None]
    assert columns[1][1:] == ("0", 3, 3) and columns[2][1:] == ("0", -1, -1)
    assert signs == ["+", "-", "+"]
    assert [p["x_tex"] for p in data["points"]] == [r"-\infty", "-1", "1", r"+\infty"]
    assert data["points"][0]["right"] == {"value": None, "tex": r"-\infty"}


def test_reciprocal_table():
    columns, signs, data = table("1/x")

    assert columns == [
        (None, None, None, 0),
        (0, "||", None, None),
        (None, None, 0, None),
    ]
    middle = data["points"][1]
    assert not middle["defined"]
    assert (middle["left"]["tex"], middle["right"]["tex"]) == (r"-\infty", r"+\infty")
    assert signs == ["-", "-"]


def test_rational_table():
    columns, signs, data = table("(x+1)/(x-1)")

    assert [c[0] for c in columns] == [None, 1, None]
    assert columns[0][3] == 1 and columns[2][2] == 1 and columns[1][1] == "||"
    assert data["points"][1]["left"]["tex"] == r"-\infty"
    assert signs == ["-", "-"]


def test_square_root_table_has_area_outside_domain():
    columns, signs, _ = table("sqrt(x)")

    assert columns[1] == (0, "||", None, 0)
    assert columns[2][2:] == (None, None) and columns[0][2:] == (None, None)
    assert signs == [None, "+"]


def test_table_with_three_irrational_roots():
    columns, signs, data = table("x^4 - 4x^2 + x")

    assert [c[0] for c in columns[1:-1]] == pytest.approx([-1.4730, 0.1260, 1.3470], abs=1e-4)
    assert signs == ["-", "+", "-", "+"]
    assert data["points"][1]["x_tex"] == "-1{,}47"


def test_table_keeps_exact_surds():
    _, _, data = table("x^3 - 6x")

    assert [p["x_tex"] for p in data["points"][1:-1]] == [r"- \sqrt{2}", r"\sqrt{2}"]


def test_table_keeps_corner_of_absolute_value():
    columns, signs, _ = table("abs(x^2-1)")

    assert [(c[0], c[1]) for c in columns[1:-1]] == [(-1, "||"), (0, "0"), (1, "||")]
    assert signs == ["-", "+", "-", "+"]


@pytest.mark.parametrize(
    ("expression", "message"),
    [
        ("sin(x)", "lượng giác"),
        ("tan(x) + x", "lượng giác"),
        ("5", "không đổi"),
        ("x^x", "Không giải được"),
        ("(x^2-1)(x^2-4)(x^2-9)(x^2-16)", "quá nhiều mốc"),
    ],
)
def test_table_refuses_what_it_cannot_solve(expression, message):
    with pytest.raises(FigureError, match=message):
        table(expression)


# --- Tiến trình SymPy -----------------------------------------------------------------------------


def child_processes():
    me = str(os.getpid())
    found = []
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            if stat.read_text().rsplit(")", 1)[1].split()[1] == me:
                found.append(stat.parent.name)
        except OSError:
            continue
    return found


def test_kills_sympy_that_runs_too_long(monkeypatch):
    # x^x làm solveset chạy không dừng.
    monkeypatch.setattr(functions, "SYMPY_TIMEOUT_SECONDS", 3)
    before = child_processes()
    started = time.monotonic()

    with pytest.raises(FigureError, match="quá lâu"):
        graph("x^x")

    assert time.monotonic() - started < 6
    assert child_processes() == before


async def test_sympy_does_not_block_event_loop(monkeypatch):
    monkeypatch.setattr(functions, "SYMPY_TIMEOUT_SECONDS", 2)
    task = asyncio.create_task(asyncio.to_thread(graph, "x^x"))
    ticks = 0
    while not task.done():
        await asyncio.sleep(0.05)
        ticks += 1

    assert ticks > 20
    with pytest.raises(FigureError):
        task.result()
