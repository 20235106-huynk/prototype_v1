/** Chuyển đổi, kiểm tra sơ bộ và ánh xạ lỗi máy chủ cho form sửa hình khoa học. */
import type {
  CircuitComponent,
  CircuitFigure,
  DataChartFigure,
  Figure,
  FigureKind,
  ForceDiagramFigure,
  FunctionGraphFigure,
  Geometry2DFigure,
  LensRayFigure,
  MoleculeFigure,
  PeriodicTableFigure,
  SolidGeometryFigure,
  VariationTableFigure,
} from "@lecture/design-system";

export interface FunctionGraphForm {
  kind: "function_graph";
  expression: string;
  x_min: string;
  x_max: string;
}

export interface VariationTableForm {
  kind: "variation_table";
  expression: string;
}

export interface Geometry2DPointForm {
  name: string;
  x: string;
  y: string;
}

export interface Geometry2DConstructionForm {
  type: Geometry2DFigure["constructions"][number]["type"];
  vertex: number | null;
}

export interface Geometry2DForm {
  kind: "geometry_2d";
  points: Geometry2DPointForm[];
  constructions: Geometry2DConstructionForm[];
}

export interface SolidGeometryForm {
  kind: "solid_geometry";
  solid: SolidGeometryFigure["solid"];
  vertex_names: string[];
}

export interface DataChartRowForm {
  label: string;
  value: string;
}

export interface DataChartForm {
  kind: "data_chart";
  chart_type: DataChartFigure["chart_type"];
  rows: DataChartRowForm[];
  x_label: string;
  y_label: string;
}

export interface ForceDiagramForm {
  kind: "force_diagram";
  scene: ForceDiagramFigure["scene"];
  angle_degrees: string;
  mass_kg: string;
  friction: { static: string; kinetic: string } | null;
}

export interface LensRayForm {
  kind: "lens_ray";
  lens: LensRayFigure["lens"];
  focal_length: string;
  object_distance: string;
  object_height: string;
}

export interface CircuitForm {
  kind: "circuit";
  loop: (CircuitComponent | { branches: CircuitComponent[][] })[];
}

export interface MoleculeForm {
  kind: "molecule";
  name: string;
}

export interface PeriodicTableForm {
  kind: "periodic_table";
  highlighted: string;
}

export type FigureForm =
  | FunctionGraphForm
  | VariationTableForm
  | Geometry2DForm
  | SolidGeometryForm
  | DataChartForm
  | ForceDiagramForm
  | LensRayForm
  | CircuitForm
  | MoleculeForm
  | PeriodicTableForm;

export interface ServerFieldErrorLike {
  type: string;
  loc: (string | number)[];
  msg: string;
  ctx?: Record<string, unknown>;
}

export const SOLID_VERTEX_NAMES: Record<SolidGeometryFigure["solid"], string[]> = {
  triangular_pyramid: ["S", "A", "B", "C"],
  square_pyramid: ["S", "A", "B", "C", "D"],
  triangular_prism: ["A", "B", "C", "A'", "B'", "C'"],
  box: ["A", "B", "C", "D", "A'", "B'", "C'", "D'"],
  cone: ["S", "O"],
  cylinder: ["O", "O'"],
  sphere: ["O"],
};

const FIGURE_KINDS = new Set<string>([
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
]);

function formatNumber(n: number): string {
  const clean = Object.is(n, -0) ? 0 : n;
  return String(clean).replace(".", ",");
}

function parseNumber(text: string): number | null {
  const trimmed = text.trim();
  if (!trimmed) return null;
  if (!/^[+-]?(\d+([.,]\d*)?|[.,]\d+)([eE][+-]?\d+)?$/.test(trimmed)) return null;
  const normalized = trimmed.replace(",", ".");
  const value = Number(normalized);
  if (!Number.isFinite(value)) return null;
  return Object.is(value, -0) ? 0 : value;
}

function cloneLoop(loop: CircuitFigure["loop"]): CircuitForm["loop"] {
  return loop.map((item) =>
    "branches" in item
      ? { branches: item.branches.map((branch) => branch.map((c) => ({ ...c }))) }
      : { ...item }
  );
}

export function toForm(figure: Figure): FigureForm {
  switch (figure.kind) {
    case "function_graph":
      return {
        kind: "function_graph",
        expression: figure.expression,
        x_min: formatNumber(figure.x_min),
        x_max: formatNumber(figure.x_max),
      };
    case "variation_table":
      return {
        kind: "variation_table",
        expression: figure.expression,
      };
    case "geometry_2d":
      return {
        kind: "geometry_2d",
        points: figure.points.map((p) => ({
          name: p.name,
          x: formatNumber(p.x),
          y: formatNumber(p.y),
        })),
        constructions: figure.constructions.map((c) => {
          const idx =
            c.vertex != null ? figure.points.findIndex((p) => p.name === c.vertex) : -1;
          return { type: c.type, vertex: idx !== -1 ? idx : null };
        }),
      };
    case "solid_geometry":
      return {
        kind: "solid_geometry",
        solid: figure.solid,
        vertex_names: [...figure.vertex_names],
      };
    case "data_chart":
      return {
        kind: "data_chart",
        chart_type: figure.chart_type,
        rows: figure.labels.map((label, idx) => ({
          label,
          value: formatNumber(figure.values[idx] ?? 0),
        })),
        x_label: figure.x_label,
        y_label: figure.y_label,
      };
    case "force_diagram":
      return {
        kind: "force_diagram",
        scene: figure.scene,
        angle_degrees: formatNumber(figure.angle_degrees),
        mass_kg: formatNumber(figure.mass_kg),
        friction: figure.friction
          ? {
              static: formatNumber(figure.friction.static),
              kinetic: formatNumber(figure.friction.kinetic),
            }
          : null,
      };
    case "lens_ray":
      return {
        kind: "lens_ray",
        lens: figure.lens,
        focal_length: formatNumber(figure.focal_length),
        object_distance: formatNumber(figure.object_distance),
        object_height: formatNumber(figure.object_height),
      };
    case "circuit":
      return {
        kind: "circuit",
        loop: cloneLoop(figure.loop),
      };
    case "molecule":
      return {
        kind: "molecule",
        name: figure.name,
      };
    case "periodic_table":
      return {
        kind: "periodic_table",
        highlighted: figure.highlighted.join(", "),
      };
  }
}

export function readForm(
  form: FigureForm
): { figure: Figure | null; errors: Record<string, string> } {
  const errors: Record<string, string> = {};

  const requireText = (path: string, value: string): string => {
    const trimmed = value.trim();
    if (!trimmed) errors[path] = "Vui lòng nhập thông tin này.";
    return trimmed;
  };

  const requireNumber = (path: string, value: string): number => {
    const parsed = parseNumber(value);
    if (parsed === null) {
      errors[path] = value.trim() ? "Vui lòng nhập số hợp lệ." : "Vui lòng nhập số.";
      return 0;
    }
    return parsed;
  };

  let figure: Figure;

  switch (form.kind) {
    case "function_graph": {
      const expression = requireText("expression", form.expression);
      const x_min = requireNumber("x_min", form.x_min);
      const x_max = requireNumber("x_max", form.x_max);
      figure = { kind: "function_graph", expression, x_min, x_max } satisfies FunctionGraphFigure;
      break;
    }
    case "variation_table": {
      const expression = requireText("expression", form.expression);
      figure = { kind: "variation_table", expression } satisfies VariationTableFigure;
      break;
    }
    case "geometry_2d": {
      const points = form.points.map((p, idx) => ({
        name: requireText(`points.${idx}.name`, p.name),
        x: requireNumber(`points.${idx}.x`, p.x),
        y: requireNumber(`points.${idx}.y`, p.y),
      }));
      figure = {
        kind: "geometry_2d",
        points,
        constructions: form.constructions.map((c) => ({
          type: c.type,
          vertex: c.vertex !== null ? (points[c.vertex]?.name ?? null) : null,
        })),
      } satisfies Geometry2DFigure;
      break;
    }
    case "solid_geometry": {
      const vertex_names = form.vertex_names.map((name, idx) =>
        requireText(`vertex_names.${idx}`, name)
      );
      figure = {
        kind: "solid_geometry",
        solid: form.solid,
        vertex_names,
      } satisfies SolidGeometryFigure;
      break;
    }
    case "data_chart": {
      const labels: string[] = [];
      const values: number[] = [];
      form.rows.forEach((row, idx) => {
        labels.push(row.label);
        values.push(requireNumber(`rows.${idx}.value`, row.value));
      });
      figure = {
        kind: "data_chart",
        chart_type: form.chart_type,
        labels,
        values,
        x_label: form.x_label,
        y_label: form.y_label,
      } satisfies DataChartFigure;
      break;
    }
    case "force_diagram": {
      const angle_degrees = requireNumber("angle_degrees", form.angle_degrees);
      const mass_kg = requireNumber("mass_kg", form.mass_kg);
      const friction = form.friction
        ? {
            static: requireNumber("friction.static", form.friction.static),
            kinetic: requireNumber("friction.kinetic", form.friction.kinetic),
          }
        : null;
      figure = {
        kind: "force_diagram",
        scene: form.scene,
        angle_degrees,
        mass_kg,
        friction,
      } satisfies ForceDiagramFigure;
      break;
    }
    case "lens_ray": {
      const focal_length = requireNumber("focal_length", form.focal_length);
      const object_distance = requireNumber("object_distance", form.object_distance);
      const object_height = requireNumber("object_height", form.object_height);
      figure = {
        kind: "lens_ray",
        lens: form.lens,
        focal_length,
        object_distance,
        object_height,
      } satisfies LensRayFigure;
      break;
    }
    case "circuit": {
      figure = {
        kind: "circuit",
        loop: cloneLoop(form.loop),
      } satisfies CircuitFigure;
      break;
    }
    case "molecule": {
      const name = requireText("name", form.name);
      figure = { kind: "molecule", name } satisfies MoleculeFigure;
      break;
    }
    case "periodic_table": {
      const highlighted = form.highlighted
        .split(/[\s,]+/)
        .map((s) => s.trim())
        .filter(Boolean);
      figure = { kind: "periodic_table", highlighted } satisfies PeriodicTableFigure;
      break;
    }
  }

  if (Object.keys(errors).length > 0) {
    return { figure: null, errors };
  }
  return { figure, errors: {} };
}

export function changeSolid(
  form: SolidGeometryForm,
  solid: SolidGeometryFigure["solid"]
): SolidGeometryForm {
  return {
    ...form,
    solid,
    vertex_names: [...SOLID_VERTEX_NAMES[solid]],
  };
}

export function changeScene(
  form: ForceDiagramForm,
  scene: ForceDiagramFigure["scene"]
): ForceDiagramForm {
  if (scene === "hanging_rope") {
    return { ...form, scene, angle_degrees: "0", friction: null };
  }
  if (scene === "flat_surface") {
    return { ...form, scene, angle_degrees: "0" };
  }
  const currentAngle = parseNumber(form.angle_degrees);
  return {
    ...form,
    scene,
    angle_degrees: currentAngle !== null && currentAngle > 0 ? form.angle_degrees : "30",
  };
}

export function renamePoint(
  form: Geometry2DForm,
  index: number,
  name: string
): Geometry2DForm {
  return {
    ...form,
    points: form.points.map((p, idx) => (idx === index ? { ...p, name } : p)),
  };
}

export function addPoint(form: Geometry2DForm): Geometry2DForm {
  if (form.points.length >= 4) return form;
  const coord = (text: string) => parseNumber(text) ?? 0;
  // Bỏ số lẻ do phép cộng số thực, ví dụ 0.30000000000000004.
  const round = (n: number) => Number(n.toFixed(6));
  const [a, b, c] = form.points;
  const dx = coord(a?.x ?? "0") + coord(c?.x ?? "0") - coord(b?.x ?? "0");
  const dy = coord(a?.y ?? "0") + coord(c?.y ?? "0") - coord(b?.y ?? "0");
  const used = new Set(form.points.map((p) => p.name));
  const name = ["D", "E", "M", "N", "P", "Q"].find((n) => !used.has(n)) ?? "D";
  return {
    ...form,
    points: [...form.points, { name, x: formatNumber(round(dx)), y: formatNumber(round(dy)) }],
    constructions: form.constructions.filter(
      (item) => item.type !== "altitude" && item.type !== "median"
    ),
  };
}

export function removePoint(form: Geometry2DForm, index: number): Geometry2DForm {
  const points = form.points.filter((_, idx) => idx !== index);
  const isTriangle = points.length === 3;
  const constructions = form.constructions.flatMap((c) => {
    if (c.vertex === index) return [];
    if (!isTriangle && (c.type === "altitude" || c.type === "median")) return [];
    const vertex = c.vertex !== null && c.vertex > index ? c.vertex - 1 : c.vertex;
    return [{ ...c, vertex }];
  });
  return { ...form, points, constructions };
}

export function toggleConstruction(
  form: Geometry2DForm,
  type: Geometry2DFigure["constructions"][number]["type"],
  vertex: number | null
): Geometry2DForm {
  const targetVertex = vertex ?? null;
  const exists = form.constructions.some(
    (c) => c.type === type && c.vertex === targetVertex
  );
  const constructions = exists
    ? form.constructions.filter(
        (c) => !(c.type === type && c.vertex === targetVertex)
      )
    : [...form.constructions, { type, vertex: targetVertex }];
  return { ...form, constructions };
}

function sameValue(a: unknown, b: unknown): boolean {
  if (Object.is(a, b)) return true;
  if (typeof a !== typeof b || a === null || b === null) return false;
  if (Array.isArray(a)) {
    return Array.isArray(b) && a.length === b.length && a.every((v, i) => sameValue(v, b[i]));
  }
  if (typeof a === "object") {
    if (Array.isArray(b)) return false;
    const objA = a as Record<string, unknown>;
    const objB = b as Record<string, unknown>;
    const keysA = Object.keys(objA);
    const keysB = Object.keys(objB);
    if (keysA.length !== keysB.length) return false;
    return keysA.every((k) => Object.hasOwn(objB, k) && sameValue(objA[k], objB[k]));
  }
  return false;
}

export function sameFigure(a: Figure, b: Figure): boolean {
  return sameValue(a, b);
}

function capitalize(text: string): string {
  if (!text) return text;
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function formatCtxNumber(value: unknown): string {
  return typeof value === "number" ? formatNumber(value) : String(value ?? "");
}

function translateErrorMessage(err: ServerFieldErrorLike, rawMsg: string): string {
  const ctx = err.ctx ?? {};
  switch (err.type) {
    case "less_than":
      return `Phải nhỏ hơn ${formatCtxNumber(ctx.lt)}.`;
    case "less_than_equal":
      return `Không được lớn hơn ${formatCtxNumber(ctx.le)}.`;
    case "greater_than":
      return `Phải lớn hơn ${formatCtxNumber(ctx.gt)}.`;
    case "greater_than_equal":
      return `Không được nhỏ hơn ${formatCtxNumber(ctx.ge)}.`;
    case "string_too_long":
      return `Tối đa ${ctx.max_length} ký tự.`;
    case "string_too_short":
      return `Cần ít nhất ${ctx.min_length} ký tự.`;
    case "too_long":
      return `Tối đa ${ctx.max_length} mục.`;
    case "too_short":
      return `Cần ít nhất ${ctx.min_length} mục.`;
    case "missing":
      return "Vui lòng nhập thông tin này.";
    case "float_parsing":
    case "int_parsing":
      return "Vui lòng nhập số hợp lệ.";
    case "value_error": {
      const cleaned = rawMsg
        .replace(/\bincircle\b/g, "đường tròn nội tiếp")
        .replace(/\bcircumcircle\b/g, "đường tròn ngoại tiếp");
      if (/^[A-Za-z\s.,:;!?-]+$/.test(cleaned)) {
        return "Giá trị chưa hợp lệ.";
      }
      return capitalize(cleaned);
    }
    default: {
      if (/[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]/i.test(rawMsg)) {
        return capitalize(rawMsg);
      }
      return "Giá trị chưa hợp lệ.";
    }
  }
}

function mapPath(form: FigureForm, rawLoc: (string | number)[]): string | null {
  const parts = [...rawLoc];
  if (parts[0] === "body") parts.shift();
  if (parts[0] === "figure") parts.shift();
  if (typeof parts[0] === "string" && FIGURE_KINDS.has(parts[0])) {
    parts.shift();
  }

  // Mạch điện: máy chủ thử cả hai nhánh union nên bỏ nhánh không khớp dữ liệu đang có.
  if (form.kind === "circuit" && parts[0] === "loop" && typeof parts[1] === "number") {
    const item = form.loop[parts[1]];
    if (!item) return null;
    const isParallel = "branches" in item;
    if (parts[2] === "CircuitComponent" || parts[2] === "ParallelGroup") {
      if (isParallel && parts[2] === "CircuitComponent") return null;
      if (!isParallel && parts[2] === "ParallelGroup") return null;
      parts.splice(2, 1);
    }
  }

  if (form.kind === "data_chart") {
    if (parts[0] === "labels") {
      return typeof parts[1] === "number" ? `rows.${parts[1]}.label` : "rows";
    }
    if (parts[0] === "values") {
      return typeof parts[1] === "number" ? `rows.${parts[1]}.value` : "rows";
    }
  }

  if (form.kind === "periodic_table" && parts[0] === "highlighted") {
    return "highlighted";
  }

  return parts.map(String).join(".");
}

export function serverErrors(
  form: FigureForm,
  details: ServerFieldErrorLike[]
): Record<string, string> {
  const result: Record<string, string> = {};

  for (const err of details) {
    let key = mapPath(form, err.loc);
    if (key === null) continue;

    let msg = err.msg.replace(/^Value error,\s*/i, "");

    if (key === "" && err.type === "value_error") {
      const colonMatch = msg.match(/^([a-zA-Z_][a-zA-Z0-9_]*):\s*(.+)$/);
      if (colonMatch) {
        const [, field, rest] = colonMatch;
        const mapped = mapPath(form, [field]);
        key = mapped ?? field;
        msg = rest;
      } else if (form.kind === "function_graph" && msg.includes("x_max") && msg.includes("x_min")) {
        key = "x_max";
        msg = msg.replace(/x_max/g, "giá trị lớn nhất").replace(/x_min/g, "giá trị nhỏ nhất");
      }
    }

    if (!(key in result)) {
      result[key] = translateErrorMessage(err, msg);
    }
  }

  return result;
}
