"""Test phần tính của sơ đồ lực, thấu kính, mạch điện và dữ liệu hóa học."""

import math
import re
from collections import Counter

import pytest
from pydantic import ValidationError

from app.media.figures.physics import compute_forces, compute_lens_image, layout_circuit
from app.media.figures.spec import (
    Circuit,
    ForceDiagram,
    LensRay,
    Molecule,
    PeriodicTable,
    load_elements,
    load_molecules,
)

# --- Lực ------------------------------------------------------------------------------------------


def forces(scene="inclined_plane", angle=30, friction=None, mass=2):
    data = compute_forces(
        ForceDiagram(
            kind="force_diagram",
            scene=scene,
            angle_degrees=angle,
            mass_kg=mass,
            friction=friction and {"static": friction[0], "kinetic": friction[1]},
        )
    )
    return data, {f["name"]: f for f in data["forces"]}


def test_incline_without_friction_slides():
    data, by_name = forces()

    assert data["status"] == "sliding" and data["acceleration"] == pytest.approx(4.9)
    assert set(by_name) == {"P", "N"}
    assert by_name["N"]["angle"] - data["angle_degrees"] == 90  # phản lực vuông góc mặt nghiêng
    assert by_name["N"]["magnitude"] == pytest.approx(19.6 * math.cos(math.pi / 6))
    assert by_name["P"]["angle"] == 270 and by_name["P"]["text"] == "19,6 N"


def test_incline_friction_slides():
    data, by_name = forces(friction=(0.4, 0.3))

    rubbing = 0.3 * 19.6 * math.cos(math.pi / 6)
    assert data["status"] == "sliding"
    assert by_name["Fms"]["magnitude"] == pytest.approx(rubbing)
    assert by_name["Fms"]["angle"] == 30  # hướng lên dốc
    assert data["acceleration"] == pytest.approx((9.8 - rubbing) / 2)


@pytest.mark.parametrize("static", [0.7, math.tan(math.pi / 6)], ids=["rest", "threshold"])
def test_incline_friction_holds(static):
    data, by_name = forces(friction=(static, 0.3))

    assert data["status"] == "rest" and data["acceleration"] == 0
    assert by_name["Fms"]["magnitude"] == pytest.approx(9.8)  # cân bằng P·sin30


@pytest.mark.parametrize(
    ("scene", "names"), [("flat_surface", {"P", "N"}), ("hanging_rope", {"P", "T"})]
)
def test_body_at_rest(scene, names):
    data, by_name = forces(scene, 0)

    assert data["status"] == "rest" and set(by_name) == names
    assert {f["magnitude"] for f in by_name.values()} == {19.6}


@pytest.mark.parametrize(
    ("scene", "angle", "friction"),
    [
        ("inclined_plane", 0, None),
        ("flat_surface", 30, None),
        ("hanging_rope", 0, (0.5, 0.4)),
        ("inclined_plane", 30, (0.2, 0.3)),
    ],
)
def test_rejects_impossible_scene(scene, angle, friction):
    with pytest.raises(ValidationError):
        forces(scene, angle, friction)


# --- Thấu kính ------------------------------------------------------------------------------------


def lens(kind, d, f=2, h=1):
    return compute_lens_image(
        LensRay(
            kind="lens_ray", lens=kind, focal_length=f, object_distance=d, object_height=h
        )
    )


def passes_through(line, x, y):
    """Điểm nằm trên đường thẳng qua hai điểm cuối của line."""
    (x1, y1), (x2, y2) = line[-2], line[-1]
    return (x2 - x1) * (y - y1) == pytest.approx((y2 - y1) * (x - x1), abs=1e-9)


def test_converging_beyond_focus_gives_real_image():
    data = lens("converging", 3)
    image = data["image"]

    assert (image["distance"], image["height"]) == (6, -2)
    assert image["real"] and image["inverted"] and image["magnification"] == 2
    for ray in data["rays"]:
        assert passes_through(ray["solid"], 6, -2) and ray["dashed"] == []
    assert passes_through(data["rays"][0]["solid"], 2, 0)  # qua F'


def test_object_at_focus_gives_parallel_rays():
    data = lens("converging", 2)
    slopes = [
        (r["solid"][2][1] - r["solid"][1][1]) / (r["solid"][2][0] - r["solid"][1][0])
        for r in data["rays"]
    ]

    assert data["image"] is None and slopes == pytest.approx([-0.5, -0.5])


@pytest.mark.parametrize(
    ("kind", "d", "distance", "height"),
    [("converging", 1, -2, 2), ("diverging", 3, -1.2, 0.4), ("diverging", 2, -1, 0.5)],
)
def test_virtual_image_is_dashed_and_upright(kind, d, distance, height):
    data = lens(kind, d)
    image = data["image"]

    assert image["distance"] == pytest.approx(distance)
    assert image["height"] == pytest.approx(height)
    assert not image["real"] and not image["inverted"]
    # Phần kéo dài của tia ló và tia qua quang tâm cùng đi qua ảnh.
    assert passes_through(data["rays"][0]["dashed"], distance, height)
    assert passes_through(data["rays"][1]["solid"], distance, height)
    assert data["bbox"][0] <= min(distance, -d)


@pytest.mark.parametrize(("d", "h"), [(2.01, 1), (30, 1), (0.1, 1), (3, 10), (3, 0.01)])
def test_rejects_lens_that_cannot_be_drawn(d, h):
    with pytest.raises(ValidationError):
        lens("converging", d, h=h)


# --- Mạch điện ------------------------------------------------------------------------------------


def part(kind, label=""):
    return {"type": kind, "label": label}


def circuit(*loop):
    return Circuit(kind="circuit", loop=list(loop))


def test_parallel_circuit_layout_is_connected():
    data = layout_circuit(
        circuit(
            part("source", "12 V"),
            part("ammeter"),
            {"branches": [[part("resistor"), part("lamp")], [part("capacitor")], [part("switch")]
                          + [part("resistor")]]},
        )
    )
    assert len(data["components"]) == 7
    source = data["components"][-1]
    assert source["type"] == "source" and source["start"][1] == 0

    # Mọi đầu dây và đầu linh kiện phải gặp một thứ khác, không có đầu hở.
    segments = data["wires"] + [[c["start"], c["end"]] for c in data["components"]]

    def touches(point, segment):
        (x1, y1), (x2, y2) = segment
        x, y = point
        return (
            min(x1, x2) - 1e-9 <= x <= max(x1, x2) + 1e-9
            and min(y1, y2) - 1e-9 <= y <= max(y1, y2) + 1e-9
        )

    for i, segment in enumerate(segments):
        for end in segment:
            assert any(touches(end, other) for j, other in enumerate(segments) if j != i), end
    # Ba nhánh ở ba độ cao khác nhau, linh kiện không đè nhau.
    places = [(c["start"][0], c["start"][1]) for c in data["components"]]
    assert len(set(places)) == len(places)
    assert len({y for _, y in places}) == 4
    assert data["height"] == max(y for _, y in places)


def test_circuit_of_sources_only_has_two_sides():
    data = layout_circuit(circuit(part("source"), part("source")))

    assert {c["start"][1] for c in data["components"]} == {0, 2.5}


@pytest.mark.parametrize(
    "loop",
    [
        [part("resistor"), part("lamp")],
        [part("source"), part("voltmeter")],
        [part("source"), {"branches": [[part("ammeter")], [part("lamp")]]}],
        [part("source"), {"branches": [[part("lamp")]]}],
    ],
    ids=["no_source", "series_voltmeter", "short_circuit", "one_branch"],
)
def test_rejects_bad_circuit(loop):
    with pytest.raises(ValidationError):
        circuit(*loop)


# --- Hóa học --------------------------------------------------------------------------------------

VALENCE = {"C": 4, "N": 3, "O": 2, "H": 1, "Cl": 1}
TOKEN = re.compile(r"\*6\(|\[[^\]]*\]|[-=~()]|(?:Cl|[CNOH])(?:_\d)?(?:(?:Cl|[CNOH])(?:_\d)?)*")


def parse_chemfig(code):
    """Đọc tập con chemfig đang dùng: nhóm nguyên tử, liên kết, nhánh và vòng 6."""
    assert "".join(TOKEN.findall(code)) == code
    groups, bonds = [], []  # nhóm: chuỗi nguyên tử ("" là carbon ngầm); liên kết: (a, b, bậc)

    def add(text):
        groups.append(text)
        return len(groups) - 1

    tokens = TOKEN.findall(code)

    def walk(i, current, ring):
        """ring = (đỉnh đầu, số liên kết vòng còn lại)."""
        while i < len(tokens) and tokens[i] != ")":
            token = tokens[i]
            if token == "(":
                i = walk(i + 1, current, None)
            elif token == "*6(":
                if current is None:
                    current = add("")
                i = walk(i + 1, current, [current, 6])
            elif token in "-=~":
                order = "-=~".index(token) + 1
                i += 1
                if tokens[i].startswith("["):
                    i += 1
                text = ""
                if i < len(tokens) and tokens[i][0] in "CNOH":
                    text = tokens[i]
                    i += 1
                if ring and ring[1] == 1:
                    target = ring[0]
                else:
                    target = add(text)
                if ring:
                    ring[1] -= 1
                bonds.append((current, target, order))
                current = target
                continue
            else:
                current = add(token)
            i += 1
        assert ring is None or ring[1] == 0, "vòng không đủ 6 liên kết"
        return i

    assert walk(0, None, None) == len(tokens)
    return groups, bonds


def formula_of(text):
    counts = Counter()
    for symbol, number in re.findall(r"(Cl|[CNOH])(?:_?(\d+))?", text):
        counts[symbol] += int(number or 1)
    return counts


@pytest.mark.parametrize(
    "molecule",
    list({m["name"]: m for m in load_molecules().values()}.values()),
    ids=lambda m: m["name"],
)
def test_chemfig_matches_formula_and_valence(molecule):
    groups, bonds = parse_chemfig(molecule["chemfig"])
    used = Counter()
    for a, b, order in bonds:
        used[a] += order
        used[b] += order
    total = Counter()
    for i, text in enumerate(groups):
        atoms = formula_of(text) if text else Counter({"C": 1, "H": 4 - used[i]})
        heavy = [s for s in atoms if s != "H"]
        if text:
            # Mỗi nhóm một nguyên tử nặng (hoặc một H): hóa trị phải vừa đủ.
            assert len(heavy) <= 1
            symbol = heavy[0] if heavy else "H"
            hydrogens = atoms["H"] if heavy else 0
            assert used[i] + hydrogens == VALENCE[symbol], f"{text}: sai hóa trị"
        else:
            assert atoms["H"] >= 0
        total += atoms

    assert +total == formula_of(molecule["formula"])


def test_molecule_names_do_not_collide():
    entries = list({m["name"]: m for m in load_molecules().values()}.values())
    keys = [k.casefold() for m in entries for k in (m["name"], *m["aliases"])]

    assert len(keys) == len(set(keys))


def test_molecule_is_chosen_by_name_only():
    assert Molecule(kind="molecule", name=" Ancol etylic ").name == "Ancol etylic"
    for bad in ("cholesterol", r"\input{/etc/hostname}"):
        with pytest.raises(ValidationError, match="Chưa có công thức"):
            Molecule(kind="molecule", name=bad)


def test_periodic_table_data():
    data = load_elements()
    elements = data["elements"]

    assert [e["z"] for e in elements] == list(range(1, 119))
    assert len({e["symbol"] for e in elements}) == 118
    assert all(e["category"] in data["categories"] for e in elements)
    placed = [(e["group"], e["period"]) for e in elements if e["group"]]
    assert len(placed) == len(set(placed))
    assert Counter(e["period"] for e in elements) == {1: 2, 2: 8, 3: 8, 4: 18, 5: 18, 6: 32, 7: 32}
    assert {e["symbol"] for e in elements if e["group"] == 1} == {
        "H", "Li", "Na", "K", "Rb", "Cs", "Fr"
    }
    assert data["groups"]["17"] == {"label": "VIIA", "name": "Halogen"}


def test_periodic_table_rejects_unknown_symbol():
    with pytest.raises(ValidationError, match="Xx"):
        PeriodicTable(kind="periodic_table", highlighted=["Na", "Xx"])


def test_light_object_does_not_show_zero_newton():
    figure = ForceDiagram(kind="force_diagram", scene="flat_surface", mass_kg=0.001)
    assert {f["text"] for f in compute_forces(figure)["forces"]} == {"0,0098 N"}
