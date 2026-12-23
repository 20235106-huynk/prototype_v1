"""Thông số của 10 loại hình khoa học. Chỉ ghi dữ kiện của bài, không ghi giá trị suy ra được.

Kiểu TypeScript tương ứng: packages/design-system/src/types/figure.ts.
"""

import json
import math
from functools import cache
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.media.figures.expression import parse_tree

FigureKind = Literal[
    "function_graph",
    "variation_table",
    "geometry_2d",
    "solid_geometry",
    "data_chart",
    "force_diagram",
    "lens_ray",
    "circuit",
    "molecule",
    "periodic_table",
]

Label = Annotated[str, Field(max_length=60)]
PointName = Annotated[str, Field(min_length=1, max_length=4)]
Expression = Annotated[str, Field(min_length=1, max_length=200)]  # ví dụ "x^3 - 3*x + 1"
Coordinate = Annotated[float, Field(ge=-10_000, le=10_000)]

_DATA_DIR = Path(__file__).parent / "data"


@cache
def load_molecules() -> dict[str, dict[str, Any]]:
    """Tra theo mọi tên gọi (chữ thường): {name, formula, chemfig, aliases}."""
    entries = json.loads((_DATA_DIR / "molecules.json").read_text(encoding="utf-8"))
    return {key.casefold(): m for m in entries for key in (m["name"], *m["aliases"])}


@cache
def load_elements() -> dict[str, Any]:
    """{categories: {mã: tên}, groups: {số: tên}, elements: [118 nguyên tố theo Z]}."""
    return json.loads((_DATA_DIR / "elements.json").read_text(encoding="utf-8"))


class FigureModel(BaseModel):
    """Trường lạ, vô cực và NaN đều bị từ chối."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


# --- Toán ---------------------------------------------------------------------------------------


class ExpressionFigure(FigureModel):
    expression: Expression

    @field_validator("expression")
    @classmethod
    def _allowed_expression(cls, text: str) -> str:
        parse_tree(text)
        return text


class FunctionGraph(ExpressionFigure):
    kind: Literal["function_graph"]
    x_min: float = Field(default=-5, ge=-1000, le=1000)
    x_max: float = Field(default=5, ge=-1000, le=1000)

    @model_validator(mode="after")
    def _check_range(self) -> "FunctionGraph":
        if self.x_max - self.x_min < 0.01:
            raise ValueError("x_max phải lớn hơn x_min ít nhất 0,01.")
        return self


class VariationTable(ExpressionFigure):
    kind: Literal["variation_table"]


class Point(FigureModel):
    name: PointName
    x: Coordinate
    y: Coordinate


class Construction(FigureModel):
    """Đường cần dựng thêm. `vertex` là đỉnh xuất phát, chỉ dùng cho đường cao và trung tuyến."""

    type: Literal["altitude", "median", "circumcircle", "incircle"]
    vertex: PointName | None = None


def _cross(o: Point, a: Point, b: Point) -> float:
    return (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x)


def _collinear(a: Point, b: Point, c: Point) -> bool:
    """Sin của góc nhỏ nhất gần 0: hình dẹt tới mức không vẽ nổi."""
    sides = sorted(math.dist((p.x, p.y), (q.x, q.y)) for p, q in ((a, b), (b, c), (c, a)))
    return sides[0] == 0 or abs(_cross(a, b, c)) / (sides[1] * sides[2]) < 0.01


def _crosses(a: Point, b: Point, c: Point, d: Point) -> bool:
    return _cross(a, b, c) * _cross(a, b, d) < 0 and _cross(c, d, a) * _cross(c, d, b) < 0


class Geometry2D(FigureModel):
    kind: Literal["geometry_2d"]
    points: list[Point] = Field(min_length=3, max_length=4)  # theo thứ tự các đỉnh của đa giác
    constructions: list[Construction] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def _check_shape(self) -> "Geometry2D":
        names = [p.name for p in self.points]
        if len(set(names)) != len(names):
            raise ValueError("points: tên các điểm không được trùng nhau.")
        p = self.points
        triples = [(i, j, k) for i in range(len(p)) for j in range(i) for k in range(j)]
        if any(_collinear(p[i], p[j], p[k]) for i, j, k in triples):
            raise ValueError("points: có ba điểm thẳng hàng hoặc hai điểm trùng nhau.")
        if len(p) == 4 and (_crosses(p[0], p[1], p[2], p[3]) or _crosses(p[1], p[2], p[3], p[0])):
            raise ValueError("points: phải xếp theo thứ tự đỉnh, các cạnh không được cắt nhau.")
        for item in self.constructions:
            self._check_construction(item)
        return self

    def _check_construction(self, item: Construction) -> None:
        triangle = len(self.points) == 3
        if item.type in ("altitude", "median"):
            if not triangle:
                raise ValueError("constructions: đường cao và trung tuyến chỉ vẽ cho tam giác.")
            if item.vertex not in [p.name for p in self.points]:
                raise ValueError("constructions: vertex phải là tên một đỉnh trong points.")
        elif not triangle and not self._quadrilateral_has(item.type):
            raise ValueError(f"constructions: tứ giác này không có {item.type}.")

    def _quadrilateral_has(self, circle: str) -> bool:
        p = self.points
        sides = [math.dist((a.x, a.y), (b.x, b.y)) for a, b in zip(p, p[1:] + p[:1], strict=True)]
        if circle == "incircle":
            turns = [_cross(p[i - 2], p[i - 1], p[i]) > 0 for i in range(4)]
            convex = len(set(turns)) == 1
            return convex and math.isclose(sides[0] + sides[2], sides[1] + sides[3], rel_tol=1e-3)
        # Ptôlêmê: tứ giác nội tiếp khi và chỉ khi tích hai đường chéo bằng tổng tích cạnh đối.
        diagonals = math.dist((p[0].x, p[0].y), (p[2].x, p[2].y)) * math.dist(
            (p[1].x, p[1].y), (p[3].x, p[3].y)
        )
        return math.isclose(
            diagonals, sides[0] * sides[2] + sides[1] * sides[3], rel_tol=1e-3
        )


SOLID_VERTEX_NAMES: dict[str, list[str]] = {
    "triangular_pyramid": ["S", "A", "B", "C"],
    "square_pyramid": ["S", "A", "B", "C", "D"],
    "triangular_prism": ["A", "B", "C", "A'", "B'", "C'"],
    "box": ["A", "B", "C", "D", "A'", "B'", "C'", "D'"],
    "cone": ["S", "O"],
    "cylinder": ["O", "O'"],
    "sphere": ["O"],
}


class SolidGeometry(FigureModel):
    kind: Literal["solid_geometry"]
    solid: Literal[
        "triangular_pyramid",
        "square_pyramid",
        "triangular_prism",
        "box",
        "cone",
        "cylinder",
        "sphere",
    ]
    vertex_names: list[PointName] = Field(default_factory=list, max_length=8)

    @model_validator(mode="after")
    def _check_names(self) -> "SolidGeometry":
        names, expected = self.vertex_names, len(SOLID_VERTEX_NAMES[self.solid])
        if names and (len(names) != expected or len(set(names)) != expected):
            raise ValueError(f"vertex_names: khối này cần đúng {expected} tên khác nhau.")
        return self


class DataChart(FigureModel):
    kind: Literal["data_chart"]
    chart_type: Literal["bar", "line", "pie"]
    labels: list[Label] = Field(min_length=1, max_length=12)
    values: list[float] = Field(min_length=1, max_length=12)
    x_label: Label = ""
    y_label: Label = ""

    @model_validator(mode="after")
    def _check_values(self) -> "DataChart":
        if len(self.labels) != len(self.values):
            raise ValueError("values: số giá trị phải bằng số nhãn.")
        if any(abs(v) > 1e12 for v in self.values):
            raise ValueError("values: giá trị quá lớn.")
        if self.chart_type == "pie" and (min(self.values) < 0 or sum(self.values) <= 0):
            raise ValueError("values: biểu đồ quạt cần các số không âm và tổng lớn hơn 0.")
        return self


# --- Vật lí -------------------------------------------------------------------------------------


class Friction(FigureModel):
    static: float = Field(ge=0, le=2)
    kinetic: float = Field(ge=0, le=2)


class ForceDiagram(FigureModel):
    kind: Literal["force_diagram"]
    scene: Literal["flat_surface", "inclined_plane", "hanging_rope"]
    angle_degrees: float = Field(default=0, ge=0, lt=90)
    mass_kg: float = Field(gt=0, le=1e6)
    friction: Friction | None = None  # None là không có ma sát

    @model_validator(mode="after")
    def _check_scene(self) -> "ForceDiagram":
        if self.scene == "inclined_plane" and self.angle_degrees == 0:
            raise ValueError("angle_degrees: mặt nghiêng cần góc lớn hơn 0.")
        if self.scene != "inclined_plane" and self.angle_degrees != 0:
            raise ValueError("angle_degrees: chỉ mặt nghiêng mới có góc.")
        if self.scene == "hanging_rope" and self.friction:
            raise ValueError("friction: vật treo trên dây không có ma sát.")
        if self.friction and self.friction.kinetic > self.friction.static:
            raise ValueError("friction: hệ số ma sát trượt không lớn hơn hệ số ma sát nghỉ.")
        return self


class LensRay(FigureModel):
    """Ba độ dài dùng cùng một đơn vị. Tiêu cự luôn dương, loại thấu kính quyết định dấu."""

    kind: Literal["lens_ray"]
    lens: Literal["converging", "diverging"]
    focal_length: float = Field(gt=0, le=10_000)
    object_distance: float = Field(gt=0, le=10_000)
    object_height: float = Field(gt=0, le=10_000)

    @property
    def at_focus(self) -> bool:
        return self.lens == "converging" and math.isclose(self.object_distance, self.focal_length)

    @model_validator(mode="after")
    def _check_drawable(self) -> "LensRay":
        f, d = self.focal_length, self.object_distance
        if not f / 10 <= d <= f * 10:
            raise ValueError("object_distance: chỉ vẽ được từ 0,1 đến 10 lần tiêu cự.")
        if self.lens == "converging" and not self.at_focus and abs(d - f) < f / 20:
            raise ValueError("object_distance: vật quá sát tiêu điểm, ảnh quá xa để vẽ.")
        if not f / 20 <= self.object_height <= f * 3:
            raise ValueError("object_height: chiều cao vật phải từ 0,05 đến 3 lần tiêu cự.")
        return self


class CircuitComponent(FigureModel):
    type: Literal["source", "resistor", "capacitor", "lamp", "switch", "ammeter", "voltmeter"]
    label: Label = ""  # tên và trị số, ví dụ "R1 = 10 Ω"


class ParallelGroup(FigureModel):
    """Các nhánh song song. Linh kiện trong một nhánh mắc nối tiếp."""

    branches: list[Annotated[list[CircuitComponent], Field(min_length=1, max_length=4)]] = Field(
        min_length=2, max_length=4
    )


class Circuit(FigureModel):
    """Một vòng mạch kín: các phần tử mắc nối tiếp, mỗi phần tử có thể là một cụm song song."""

    kind: Literal["circuit"]
    loop: list[CircuitComponent | ParallelGroup] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def _check_circuit(self) -> "Circuit":
        groups = [e for e in self.loop if isinstance(e, ParallelGroup)]
        series = [e for e in self.loop if isinstance(e, CircuitComponent)]
        branches = [b for g in groups for b in g.branches]
        if not any(c.type == "source" for c in [*series, *(c for b in branches for c in b)]):
            raise ValueError("loop: mạch cần ít nhất một nguồn điện.")
        if any(c.type == "voltmeter" for c in series):
            raise ValueError("loop: vôn kế phải mắc song song, không mắc trên mạch chính.")
        if any(all(c.type in ("ammeter", "switch") for c in b) for b in branches):
            raise ValueError("loop: nhánh chỉ có ampe kế hoặc công tắc sẽ nối tắt mạch.")
        return self


# --- Hóa học ------------------------------------------------------------------------------------


class Molecule(FigureModel):
    kind: Literal["molecule"]
    name: str = Field(min_length=1, max_length=60)

    @field_validator("name")
    @classmethod
    def _known_molecule(cls, name: str) -> str:
        if name.strip().casefold() not in load_molecules():
            raise ValueError(f"Chưa có công thức cấu tạo của «{name}» trong danh sách.")
        return name.strip()


class PeriodicTable(FigureModel):
    kind: Literal["periodic_table"]
    highlighted: list[Annotated[str, Field(min_length=1, max_length=2)]] = Field(
        default_factory=list, max_length=20
    )

    @field_validator("highlighted")
    @classmethod
    def _known_symbols(cls, symbols: list[str]) -> list[str]:
        known = {e["symbol"] for e in load_elements()["elements"]}
        if unknown := [s for s in symbols if s not in known]:
            raise ValueError(f"Không có nguyên tố mang ký hiệu: {', '.join(unknown)}.")
        return symbols


Figure = Annotated[
    FunctionGraph
    | VariationTable
    | Geometry2D
    | SolidGeometry
    | DataChart
    | ForceDiagram
    | LensRay
    | Circuit
    | Molecule
    | PeriodicTable,
    Field(discriminator="kind"),
]
