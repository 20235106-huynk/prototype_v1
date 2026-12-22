/** Thông số hình khoa học vẽ bằng TikZ. Bản Python: apps/api/app/media/figures/spec.py. */

export interface FunctionGraphFigure {
  kind: "function_graph";
  /** Ví dụ "x^3 - 3*x + 1". */
  expression: string;
  x_min: number;
  x_max: number;
}

export interface VariationTableFigure {
  kind: "variation_table";
  expression: string;
}

export interface Geometry2DFigure {
  kind: "geometry_2d";
  /** Theo thứ tự các đỉnh của đa giác. */
  points: { name: string; x: number; y: number }[];
  constructions: {
    type: "altitude" | "median" | "circumcircle" | "incircle";
    /** Đỉnh xuất phát của đường cao hoặc trung tuyến. */
    vertex?: string | null;
  }[];
}

export interface SolidGeometryFigure {
  kind: "solid_geometry";
  solid:
    | "triangular_pyramid"
    | "square_pyramid"
    | "triangular_prism"
    | "box"
    | "cone"
    | "cylinder"
    | "sphere";
  vertex_names: string[];
}

export interface DataChartFigure {
  kind: "data_chart";
  chart_type: "bar" | "line" | "pie";
  labels: string[];
  values: number[];
  x_label: string;
  y_label: string;
}

export interface ForceDiagramFigure {
  kind: "force_diagram";
  scene: "flat_surface" | "inclined_plane" | "hanging_rope";
  angle_degrees: number;
  mass_kg: number;
  /** null là không có ma sát. */
  friction: { static: number; kinetic: number } | null;
}

export interface LensRayFigure {
  kind: "lens_ray";
  lens: "converging" | "diverging";
  /** Ba độ dài dùng cùng một đơn vị. */
  focal_length: number;
  object_distance: number;
  object_height: number;
}

export interface CircuitComponent {
  type: "source" | "resistor" | "capacitor" | "lamp" | "switch" | "ammeter" | "voltmeter";
  /** Tên và trị số, ví dụ "R1 = 10 Ω". */
  label: string;
}

export interface CircuitFigure {
  kind: "circuit";
  /** Vòng mạch kín mắc nối tiếp; mỗi phần tử có thể là một cụm nhánh song song. */
  loop: (CircuitComponent | { branches: CircuitComponent[][] })[];
}

export interface MoleculeFigure {
  kind: "molecule";
  name: string;
}

export interface PeriodicTableFigure {
  kind: "periodic_table";
  /** Ký hiệu các nguyên tố cần tô nổi. */
  highlighted: string[];
}

export type Figure =
  | FunctionGraphFigure
  | VariationTableFigure
  | Geometry2DFigure
  | SolidGeometryFigure
  | DataChartFigure
  | ForceDiagramFigure
  | LensRayFigure
  | CircuitFigure
  | MoleculeFigure
  | PeriodicTableFigure;

export type FigureKind = Figure["kind"];

export const FIGURE_KIND_LABELS: Record<FigureKind, string> = {
  function_graph: "Đồ thị hàm số",
  variation_table: "Bảng biến thiên",
  geometry_2d: "Hình học phẳng",
  solid_geometry: "Hình không gian",
  data_chart: "Biểu đồ số liệu",
  force_diagram: "Sơ đồ lực",
  lens_ray: "Tia sáng qua thấu kính",
  circuit: "Mạch điện",
  molecule: "Công thức cấu tạo",
  periodic_table: "Bảng tuần hoàn",
};
