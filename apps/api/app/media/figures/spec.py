"""Thông số của 10 loại hình khoa học. Chỉ ghi dữ kiện của bài, không ghi giá trị suy ra được.

Kiểu TypeScript tương ứng: packages/design-system/src/types/figure.ts.
"""

from typing import Annotated, Literal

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

# TODO(PR-PIPE-12): Số nhãn phải bằng số giá trị; biểu đồ quạt không nhận số âm.

class Point(FigureModel):
    name: PointName
    x: float
    y: float


class Construction(FigureModel):
    """Đường cần dựng thêm. `vertex` là đỉnh xuất phát, chỉ dùng cho đường cao và trung tuyến."""

    type: Literal["altitude", "median", "circumcircle", "incircle"]
    vertex: PointName | None = None


# TODO(PR-PIPE-12): Từ chối ba điểm thẳng hàng, tên điểm trùng, đỉnh không có trong points.
class Geometry2D(FigureModel):
    kind: Literal["geometry_2d"]
    points: list[Point] = Field(min_length=3, max_length=4)  # theo thứ tự các đỉnh của đa giác
    constructions: list[Construction] = Field(default_factory=list, max_length=6)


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


class DataChart(FigureModel):
    kind: Literal["data_chart"]
    chart_type: Literal["bar", "line", "pie"]
    labels: list[Label] = Field(min_length=1, max_length=12)
    values: list[float] = Field(min_length=1, max_length=12)
    x_label: Label = ""
    y_label: Label = ""


# --- Vật lí -------------------------------------------------------------------------------------


class Friction(FigureModel):
    static: float = Field(ge=0, le=2)
    kinetic: float = Field(ge=0, le=2)


class ForceDiagram(FigureModel):
    kind: Literal["force_diagram"]
    scene: Literal["flat_surface", "inclined_plane", "hanging_rope"]
    angle_degrees: float = Field(default=0, ge=0, lt=90)
    mass_kg: float = Field(gt=0)
    friction: Friction | None = None  # None là không có ma sát
# TODO(PR-PIPE-13): Từ chối chất không có trong data/molecules.json.


class LensRay(FigureModel):
    """Ba độ dài dùng cùng một đơn vị. Tiêu cự luôn dương, loại thấu kính quyết định dấu."""

# TODO(PR-PIPE-13): Từ chối ký hiệu không có trong data/elements.json.
    kind: Literal["lens_ray"]
    lens: Literal["converging", "diverging"]
    focal_length: float = Field(gt=0)
    object_distance: float = Field(gt=0)
    object_height: float = Field(gt=0)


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


# --- Hóa học ------------------------------------------------------------------------------------


class Molecule(FigureModel):
    kind: Literal["molecule"]
    name: str = Field(min_length=1, max_length=60)


class PeriodicTable(FigureModel):
    kind: Literal["periodic_table"]
    highlighted: list[Annotated[str, Field(min_length=1, max_length=2)]] = Field(
        default_factory=list, max_length=20
    )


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
