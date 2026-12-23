"""Test phần tính của hình phẳng, hình không gian và biểu đồ."""

import math

import pytest
from pydantic import ValidationError

from app.media.figures.geometry import compute_chart, compute_geometry, compute_solid
from app.media.figures.spec import DataChart, Geometry2D, SolidGeometry

# Tam giác 3-4-5 vuông tại A.
RIGHT = [("A", 0, 0), ("B", 3, 0), ("C", 0, 4)]


def geometry(points, *constructions):
    return Geometry2D(
        kind="geometry_2d",
        points=[{"name": n, "x": x, "y": y} for n, x, y in points],
        constructions=[{"type": t, "vertex": v} for t, v in constructions],
    )


def by_name(data):
    return {p["name"]: (p["x"], p["y"]) for p in data["points"]}


def test_altitude_median_and_circles_of_3_4_5():
    data = compute_geometry(
        geometry(
            RIGHT, ("altitude", "A"), ("median", "A"), ("circumcircle", None), ("incircle", None)
        )
    )
    points = by_name(data)

    assert points["H"] == pytest.approx((48 / 25, 36 / 25))
    assert points["M"] == pytest.approx((1.5, 2))
    centers = [c["center"] for c in data["circles"]]
    assert centers == ["M", "I"]  # tâm ngoại tiếp trùng M nên dùng chung điểm, không ghi đè nhãn
    assert points["I"] == pytest.approx((1, 1))
    assert [c["radius"] for c in data["circles"]] == pytest.approx([2.5, 1])
    assert data["right_angles"] == [["B", "H", "A"]]
    assert data["bbox"] == pytest.approx([-1, -0.5, 4, 4.5])


def test_circle_center_reuses_midpoint():
    data = compute_geometry(geometry(RIGHT, ("median", "A"), ("circumcircle", None)))

    assert [p["name"] for p in data["points"]] == ["A", "B", "C", "M"]
    assert data["circles"][0]["center"] == "M"


def test_altitude_of_right_angle_leg_is_the_leg():
    data = compute_geometry(geometry(RIGHT, ("altitude", "B")))

    assert [p["name"] for p in data["points"]] == ["A", "B", "C"]
    assert data["segments"][-1] == {"from": "B", "to": "A", "style": "altitude"}
    assert data["right_angles"] == [["C", "A", "B"]]


def test_obtuse_triangle_extends_side_to_foot():
    data = compute_geometry(
        geometry([("A", -1, 2), ("B", 0, 0), ("C", 4, 0)], ("altitude", "A"))
    )

    assert by_name(data)["H"] == pytest.approx((-1, 0))
    assert {"from": "B", "to": "H", "style": "extension"} in data["segments"]


def test_labels_point_away_from_shape():
    data = compute_geometry(geometry([("A", 0, 3), ("B", -2, 0), ("C", 2, 0)]))
    angles = {p["name"]: p["angle"] for p in data["points"]}

    assert angles["A"] == 90 and 180 < angles["B"] < 270 and 270 < angles["C"] < 360


@pytest.mark.parametrize(
    ("points", "constructions"),
    [
        ([("A", 0, 0), ("B", 1, 1), ("C", 2, 2)], ()),
        ([("A", 0, 0), ("B", 0, 0), ("C", 1, 0)], ()),
        ([("A", 0, 0), ("A", 1, 0), ("C", 0, 1)], ()),
        (RIGHT, (("altitude", "D"),)),
        (RIGHT, (("median", None),)),
        ([("A", 0, 0), ("B", 1, 1), ("C", 1, 0), ("D", 0, 1)], ()),
        ([("A", 0, 0), ("B", 1, 0), ("C", 2, 0), ("D", 0, 1)], ()),
        ([("A", 0, 0), ("B", 4, 0), ("C", 4, 2), ("D", 0, 2)], (("incircle", None),)),
        ([("A", 0, 0), ("B", 4, 0), ("C", 5, 2), ("D", 1, 2)], (("circumcircle", None),)),
        ([("A", 0, 0), ("B", 4, 0), ("C", 4, 2), ("D", 0, 2)], (("altitude", "A"),)),
    ],
    ids=[
        "collinear",
        "same_position",
        "same_name",
        "unknown_vertex",
        "missing_vertex",
        "self_crossing",
        "three_collinear",
        "rectangle_incircle",
        "parallelogram_circumcircle",
        "quadrilateral_altitude",
    ],
)
def test_rejects_impossible_geometry(points, constructions):
    with pytest.raises(ValidationError):
        geometry(points, *constructions)


def test_circles_of_quadrilaterals():
    square = [("A", 0, 0), ("B", 2, 0), ("C", 2, 2), ("D", 0, 2)]
    data = compute_geometry(geometry(square, ("incircle", None), ("circumcircle", None)))

    assert [(c["x"], c["y"]) for c in data["circles"]] == [pytest.approx((1, 1))] * 2
    assert [c["radius"] for c in data["circles"]] == pytest.approx([1, math.sqrt(2)])


@pytest.mark.parametrize(
    ("solid", "hidden"),
    [
        ("triangular_pyramid", {"AC"}),
        ("square_pyramid", {"SA", "AB", "AD"}),
        ("triangular_prism", {"AC"}),
        ("box", {"AB", "AD", "AA'"}),
    ],
)
def test_hidden_edges(solid, hidden):
    data = compute_solid(SolidGeometry(kind="solid_geometry", solid=solid))

    assert {e["from"] + e["to"] for e in data["edges"] if e["hidden"]} == hidden


@pytest.mark.parametrize("solid", ["cone", "cylinder", "sphere"])
def test_round_solids_have_hidden_back(solid):
    data = compute_solid(SolidGeometry(kind="solid_geometry", solid=solid))
    names = {p["name"] for p in data["points"]}

    assert any(a["hidden"] for a in data["arcs"])
    assert all(e["from"] in names and e["to"] in names for e in data["edges"])


def test_custom_vertex_names():
    figure = SolidGeometry(kind="solid_geometry", solid="cone", vertex_names=["I", "H"])

    assert [p["name"] for p in compute_solid(figure)["points"][:2]] == ["I", "H"]


@pytest.mark.parametrize("names", [["S", "A"], ["S", "A", "A", "B"]])
def test_rejects_wrong_vertex_names(names):
    with pytest.raises(ValidationError):
        SolidGeometry(kind="solid_geometry", solid="triangular_pyramid", vertex_names=names)


def chart(chart_type, values, labels=None):
    labels = labels or [f"N{i}" for i in range(len(values))]
    return DataChart(kind="data_chart", chart_type=chart_type, labels=labels, values=values)


def test_bar_scale_includes_zero_and_negatives():
    data = compute_chart(chart("bar", [-3, 47]))

    assert (data["y_min"], data["y_max"], data["y_step"]) == (-10, 50, 10)
    assert [t["value"] for t in data["ticks"]] == [-10, 0, 10, 20, 30, 40, 50]


def test_small_values_use_decimal_comma():
    data = compute_chart(chart("line", [0.2, 0.45]))

    assert [t["text"] for t in data["ticks"]] == ["0", "0,1", "0,2", "0,3", "0,4", "0,5"]


def test_all_zero_values_still_have_a_scale():
    data = compute_chart(chart("bar", [0, 0]))

    assert data["y_max"] > data["y_min"] == 0


def test_pie_percentages_add_to_100():
    slices = compute_chart(chart("pie", [1, 1, 1]))["slices"]

    assert [s["text"] for s in slices] == ["33,4%", "33,3%", "33,3%"]
    assert sum(s["percent"] for s in slices) == pytest.approx(100)
    assert slices[0]["start"] == 90 and slices[-1]["end"] == pytest.approx(-270)


@pytest.mark.parametrize(
    ("chart_type", "values", "labels"),
    [
        ("bar", [1, 2], ["a"]),
        ("pie", [3, -1], None),
        ("pie", [0, 0], None),
        ("bar", [1e13], None),
    ],
)
def test_rejects_bad_chart(chart_type, values, labels):
    with pytest.raises(ValidationError):
        chart(chart_type, values, labels)
