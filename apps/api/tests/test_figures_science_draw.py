"""Test phần vẽ của sơ đồ lực, thấu kính, mạch điện, phân tử và bảng tuần hoàn."""

import math

import pymupdf
import pytest

from app.media.figures.chemistry import molecule_context, molecule_entry, periodic_context
from app.media.figures.physics_drawing import (
    circuit_context,
    component_label,
    force_context,
    lens_context,
)
from app.media.figures.renderer import build_tex, compile_tex, template_environment
from app.media.figures.samples import SAMPLES
from app.media.figures.spec import Molecule, PeriodicTable, load_molecules
from tests.test_figures_render import needs_tectonic


def samples(prefix):
    return [figure for name, figure in SAMPLES.items() if name.startswith(prefix)]


def cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


@pytest.mark.parametrize("name", ["force_sliding", "force_shallow", "force_steep"])
def test_force_arrows_follow_the_slope(name):
    figure = SAMPLES[name]
    context = force_context(figure)
    tilt = math.radians(figure.angle_degrees)
    along, center = (math.cos(tilt), math.sin(tilt)), context["center"]
    vectors = {
        str(f["name"]): (f["end"][0] - center[0], f["end"][1] - center[1])
        for f in context["forces"]
    }
    weight, normal, friction = vectors.values()

    assert weight[0] == pytest.approx(0) and weight[1] < 0
    assert normal[0] * along[0] + normal[1] * along[1] == pytest.approx(0) and normal[1] > 0
    assert cross((0, 0), along, friction) == pytest.approx(0) and friction[1] > 0
    assert r"\vec{F}_{ms}" in list(vectors)[2]
    # Đáy vật nằm trên mặt dốc.
    for corner in context["block"][:2]:
        assert cross((0, 0), along, corner) == pytest.approx(0)


@pytest.mark.parametrize(
    "figure", samples("lens_"), ids=[n for n in SAMPLES if n.startswith("lens_")]
)
def test_scaled_rays_still_meet_at_the_image(figure):
    context = lens_context(figure)
    image = context["image"]
    first, second = context["rays"]

    if image is None:
        directions = [(r["solid"][-2], r["solid"][-1]) for r in (first, second)]
        slopes = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in directions]
        assert slopes[0] == pytest.approx(slopes[1])
        return
    for ray in (first, second):
        assert cross(ray["solid"][-2], ray["solid"][-1], image["tip"]) == pytest.approx(0)
    if not image["real"]:
        assert first["dashed"]


def test_lens_labels_that_coincide_are_merged():
    texts = [label["text"] for label in lens_context(SAMPLES["lens_at_focus"])["labels"]]

    assert r"$A$ $\equiv$ $F$" in texts


def test_points_that_only_look_close_are_not_called_identical():
    figure = SAMPLES["lens_at_focus"].model_copy(update={"object_distance": 2.1})
    texts = [label["text"] for label in lens_context(figure)["labels"]]

    assert "$A$" in texts and "$F$" in texts


def test_far_rays_are_clipped_so_the_object_stays_visible():
    figure = SAMPLES["lens_inside_focus"].model_copy(update={"object_distance": 0.2})
    context = lens_context(figure)

    ys = [y for ray in context["rays"] for part in ray.values() for _, y in part]
    assert max(map(abs, ys)) <= 4.81


def test_every_component_is_drawn_left_to_right():
    # Chỉ khi đó chữ A, V của rmeter mới đứng thẳng.
    for figure in samples("circuit_"):
        for part in circuit_context(figure)["components"]:
            assert part["start"][1] == part["end"][1] and part["start"][0] < part["end"][0]


@pytest.mark.parametrize(
    ("label", "code"),
    [
        ("R1 = 10 Ω", r"R\textsubscript{1} = 10 $\Omega$"),
        ("R_12", r"R\textsubscript{12}"),
        ("Đ2", r"Đ\textsubscript{2}"),
        ("12V", "12V"),
        ("R_b", r"R\_b"),
        (r"\input1{x}", r"\textbackslash{}input1\{x\}"),
        (r"\R1", r"\textbackslash{}R\textsubscript{1}"),
    ],
)
def test_component_label_only_formats_simple_indexes(label, code):
    assert component_label(label) == code


def molecules():
    return list({m["name"]: m for m in load_molecules().values()}.values())


def test_molecule_caption():
    ethanol = molecule_context(Molecule(kind="molecule", name="ancol etylic"))["molecules"][0]
    typed = molecule_context(Molecule(kind="molecule", name="CH3COOH"))["molecules"][0]
    same = molecule_context(Molecule(kind="molecule", name="H2O"))["molecules"][0]

    assert ethanol["title"] == "ancol etylic"
    assert ethanol["formula"] == r"C\textsubscript{2}H\textsubscript{6}O"
    assert typed["title"] == r"CH\textsubscript{3}COOH" and typed["formula"]
    assert same["formula"] == ""


def test_periodic_table_places_every_element_once():
    figure = PeriodicTable(kind="periodic_table", highlighted=["Na", "U"])
    cells = periodic_context(figure)["cells"]

    assert len({(round(c["x"], 3), round(c["y"], 3)) for c in cells}) == len(cells) == 118
    assert {c["symbol"] for c in cells if c["highlighted"]} == {"Na", "U"}
    assert sum(c["faded"] for c in cells) == 116
    plain = periodic_context(PeriodicTable(kind="periodic_table"))["cells"]
    assert not any(c["faded"] or c["highlighted"] for c in plain)


@needs_tectonic
async def test_every_molecule_compiles():
    entries = [molecule_entry(m, m["name"]) for m in molecules()]
    source = template_environment().get_template("molecule.tex").render(molecules=entries)

    with pymupdf.open(stream=await compile_tex(source), filetype="pdf") as pdf:
        text = pdf[0].get_text()
        assert pdf.page_count == 1

    assert all(m["name"].split()[0] in text for m in molecules())


@needs_tectonic
async def test_circuit_keeps_greek_units():
    pdf = await compile_tex(build_tex(SAMPLES["circuit_two_branches"]))

    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        text = document[0].get_text()

    # Ω và µ có hai mã Unicode mỗi chữ.
    assert {"\u03a9", "\u2126"} & set(text) and {"\u03bc", "\u00b5"} & set(text)
