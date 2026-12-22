"""Test thông số hình khoa học (spec/04 mục 6)."""

import json

import pytest
from pydantic import TypeAdapter, ValidationError

from app.domains.lectures.composer import ChapterSlidesDraft
from app.media.figures import Figure
from app.media.slide_spec import SlideSpec

# TODO(PR-PIPE-11): __import__('os') và 9**9**9 bị từ chối; nhãn \input{/etc/hostname} chỉ hiện
# thành chữ; 1/x không có nét nối qua x = 0; y = x³ − 3x + 1 có cực đại 3 tại −1, cực tiểu −1 tại 1.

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
