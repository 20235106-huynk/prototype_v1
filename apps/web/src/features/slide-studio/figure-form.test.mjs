// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import {
  addPoint,
  changeScene,
  changeSolid,
  readForm,
  removePoint,
  renamePoint,
  sameFigure,
  serverErrors,
  toForm,
  toggleConstruction,
} from "./figure-form.ts";

const R = (label) => ({ type: "resistor", label });
const INCLINE = {
  kind: "force_diagram",
  scene: "inclined_plane",
  angle_degrees: 30,
  mass_kg: 2.5,
  friction: { static: 0.3, kinetic: 0.2 },
};
const TRIANGLE = {
  kind: "geometry_2d",
  points: [
    { name: "A", x: 1, y: 4 },
    { name: "B", x: 0, y: 0 },
    { name: "C", x: 5, y: -0.5 },
  ],
  constructions: [
    { type: "altitude", vertex: "A" },
    { type: "circumcircle", vertex: null },
  ],
};
const CIRCUIT = {
  kind: "circuit",
  loop: [{ type: "source", label: "U = 12 V" }, { branches: [[R("R1 = 10 Ω")], [R("R2"), R("R3")]] }],
};
const CHART = {
  kind: "data_chart",
  chart_type: "bar",
  labels: ["Tháng 1", "Tháng 2"],
  values: [12.5, 30],
  x_label: "Tháng",
  y_label: "mm",
};
const FIGURES = [
  { kind: "function_graph", expression: "x^3 - 3*x + 1", x_min: -3, x_max: 3 },
  { kind: "variation_table", expression: "x^2" },
  TRIANGLE,
  { kind: "solid_geometry", solid: "cone", vertex_names: ["S", "O"] },
  CHART,
  INCLINE,
  { kind: "force_diagram", scene: "hanging_rope", angle_degrees: 0, mass_kg: 1, friction: null },
  { kind: "lens_ray", lens: "converging", focal_length: 10, object_distance: 30, object_height: 5 },
  CIRCUIT,
  { kind: "molecule", name: "benzen" },
  { kind: "periodic_table", highlighted: ["Na", "Cl"] },
];

test("mở khung rồi không sửa gì thì thông số giữ nguyên", () => {
  for (const figure of FIGURES) {
    assert.deepEqual(readForm(toForm(figure)), { figure, errors: {} }, figure.kind);
  }
});

test("số hiện dấu phẩy, gõ phẩy hay chấm đều đọc được", () => {
  const form = toForm(INCLINE);
  assert.equal(form.mass_kg, "2,5");
  assert.equal(form.friction.static, "0,3");
  assert.equal(readForm({ ...form, mass_kg: " 3.25 " }).figure.mass_kg, 3.25);
  assert.equal(readForm({ ...form, angle_degrees: "45" }).figure.angle_degrees, 45);
});

test("số gõ dở hoặc sai thì báo tại ô đó và không có hình để vẽ", () => {
  const form = toForm(INCLINE);
  for (const text of ["", " ", "-", "abc", "1,2,3", "1e999"]) {
    const result = readForm({ ...form, angle_degrees: text });
    assert.equal(result.figure, null, text);
    assert.deepEqual(Object.keys(result.errors), ["angle_degrees"], text);
  }
  const friction = readForm({ ...form, friction: { static: "0,3", kinetic: "" } });
  assert.deepEqual(Object.keys(friction.errors), ["friction.kinetic"]);
  const plane = toForm(TRIANGLE);
  plane.points[2].y = "x";
  assert.deepEqual(Object.keys(readForm(plane).errors), ["points.2.y"]);
});

test("ô bắt buộc không được trống", () => {
  const blank = (form) => Object.keys(readForm(form).errors);
  assert.deepEqual(blank({ ...toForm(FIGURES[1]), expression: " " }), ["expression"]);
  assert.deepEqual(blank({ kind: "molecule", name: "" }), ["name"]);
  const plane = toForm(TRIANGLE);
  plane.points[0].name = "";
  assert.deepEqual(blank(plane), ["points.0.name"]);
});

test("biểu đồ sửa theo từng dòng", () => {
  const form = toForm(CHART);
  assert.deepEqual(form.rows, [
    { label: "Tháng 1", value: "12,5" },
    { label: "Tháng 2", value: "30" },
  ]);
  const more = { ...form, rows: [...form.rows, { label: "Tháng 3", value: "7" }] };
  assert.deepEqual(readForm(more).figure.labels, ["Tháng 1", "Tháng 2", "Tháng 3"]);
  assert.deepEqual(readForm(more).figure.values, [12.5, 30, 7]);
  const wrong = { ...form, rows: [form.rows[0], { label: "Tháng 2", value: "" }] };
  assert.deepEqual(Object.keys(readForm(wrong).errors), ["rows.1.value"]);
});

test("ký hiệu nguyên tố tách bằng dấu phẩy hoặc dấu cách", () => {
  const read = (highlighted) => readForm({ kind: "periodic_table", highlighted }).figure.highlighted;
  assert.equal(toForm(FIGURES[10]).highlighted, "Na, Cl");
  assert.deepEqual(read(" Na,Cl  Fe, "), ["Na", "Cl", "Fe"]);
  assert.deepEqual(read(""), []);
});

test("đổi khối thì tên đỉnh theo khối mới", () => {
  const form = changeSolid(toForm(FIGURES[3]), "square_pyramid");
  assert.equal(form.solid, "square_pyramid");
  assert.deepEqual(form.vertex_names, ["S", "A", "B", "C", "D"]);
  assert.deepEqual(changeSolid(form, "cylinder").vertex_names, ["O", "O'"]);
});

test("đổi tình huống lực thì góc và ma sát vẫn hợp lệ", () => {
  const flat = readForm(changeScene(toForm(INCLINE), "flat_surface")).figure;
  assert.equal(flat.angle_degrees, 0);
  assert.deepEqual(flat.friction, INCLINE.friction);
  const rope = readForm(changeScene(toForm(INCLINE), "hanging_rope")).figure;
  assert.deepEqual([rope.angle_degrees, rope.friction], [0, null]);
  assert.ok(readForm(changeScene(toForm(FIGURES[6]), "inclined_plane")).figure.angle_degrees > 0);
});

test("đổi tên đỉnh thì các đường dựng đi theo, kể cả khi xóa trắng rồi gõ lại", () => {
  const rename = (form, ...names) => names.reduce((f, name) => renamePoint(f, 0, name), form);
  const both = toggleConstruction(toForm(TRIANGLE), "median", 1);
  // "B" trùng tên đỉnh thứ hai trong lúc gõ dở "B1".
  for (const names of [["M"], ["", "M"], ["B", "B1"]]) {
    const { figure } = readForm(rename(both, ...names));
    assert.equal(figure.points[0].name, names.at(-1));
    assert.deepEqual(figure.constructions, [
      { type: "altitude", vertex: names.at(-1) },
      { type: "circumcircle", vertex: null },
      { type: "median", vertex: "B" },
    ]);
  }
});

test("bỏ đỉnh thì bỏ đường dựng từ đỉnh đó, đỉnh khác giữ nguyên", () => {
  const form = toggleConstruction(toForm(TRIANGLE), "median", 2);
  const four = { ...form, points: [...form.points, { name: "D", x: "6", y: "5" }] };
  const { figure } = readForm(removePoint(four, 0));
  assert.deepEqual(figure.points.map((p) => p.name), ["B", "C", "D"]);
  assert.deepEqual(figure.constructions, [
    { type: "circumcircle", vertex: null },
    { type: "median", vertex: "C" },
  ]);
});

test("thêm đỉnh thứ tư ra hình bình hành, bỏ đường cao và trung tuyến", () => {
  const { figure } = readForm(addPoint(toForm(TRIANGLE)));
  assert.deepEqual(figure.points[3], { name: "D", x: 6, y: 3.5 });
  assert.deepEqual(figure.constructions, [{ type: "circumcircle", vertex: null }]);
  const named = renamePoint(toForm(TRIANGLE), 0, "D");
  assert.notEqual(addPoint(named).points[3].name, "D");
  const half = toForm(TRIANGLE);
  half.points[0].x = "-";
  assert.equal(addPoint(half).points.length, 4);
});

test("bật và tắt đường dựng theo thứ tự đỉnh", () => {
  const form = toForm(TRIANGLE);
  const on = toggleConstruction(form, "median", 1);
  assert.deepEqual(readForm(on).figure.constructions.at(-1), { type: "median", vertex: "B" });
  assert.deepEqual(readForm(toggleConstruction(on, "median", 1)).figure, TRIANGLE);
  assert.deepEqual(readForm(toggleConstruction(form, "circumcircle", null)).figure.constructions, [
    { type: "altitude", vertex: "A" },
  ]);
});

test("so hai hình không phụ thuộc thứ tự trường máy chủ trả về", () => {
  assert.ok(sameFigure(FIGURES[0], { expression: "x^3 - 3*x + 1", kind: "function_graph", x_max: 3, x_min: -3 }));
  assert.ok(sameFigure(INCLINE, { ...INCLINE, friction: { kinetic: 0.2, static: 0.3 } }));
  assert.ok(!sameFigure(INCLINE, { ...INCLINE, angle_degrees: 45 }));
  assert.ok(!sameFigure(FIGURES[10], { kind: "periodic_table", highlighted: ["Cl", "Na"] }));
});

const error = (kind, path, type, msg, ctx) => ({
  type,
  loc: ["body", "figure", ...(kind ? [kind] : []), ...path],
  msg,
  ctx,
});

test("lỗi giới hạn của máy chủ thành câu tiếng Việt tại đúng ô", () => {
  const form = toForm(INCLINE);
  const check = (type, ctx, number) => {
    const result = serverErrors(form, [
      error("force_diagram", ["angle_degrees"], type, "Input should be something", ctx),
    ]);
    assert.deepEqual(Object.keys(result), ["angle_degrees"]);
    assert.match(result.angle_degrees, new RegExp(number));
    assert.doesNotMatch(result.angle_degrees, /Input|should/);
  };
  check("less_than", { lt: 90 }, "90");
  check("less_than_equal", { le: 1000 }, "1000");
  check("greater_than", { gt: 0 }, "0");
  check("greater_than_equal", { ge: 0.5 }, "0,5");
  const unknown = serverErrors(form, [error("force_diagram", ["mass_kg"], "weird", "Input is weird")]);
  assert.doesNotMatch(unknown.mass_kg, /Input/);
});

test("lỗi kèm tên trường trong câu thì đưa về ô đó", () => {
  assert.deepEqual(
    serverErrors(toForm(INCLINE), [
      error("force_diagram", [], "value_error", "Value error, angle_degrees: mặt nghiêng cần góc lớn hơn 0."),
    ]),
    { angle_degrees: "Mặt nghiêng cần góc lớn hơn 0." }
  );
  const range = serverErrors(toForm(FIGURES[0]), [
    error("function_graph", [], "value_error", "Value error, x_max phải lớn hơn x_min ít nhất 0,01."),
  ]);
  assert.deepEqual(Object.keys(range), ["x_max"]);
  assert.doesNotMatch(range.x_max, /x_max|x_min/);
  const circle = serverErrors(toForm(TRIANGLE), [
    error("geometry_2d", [], "value_error", "Value error, constructions: tứ giác này không có incircle."),
  ]);
  assert.equal(circle.constructions, "Tứ giác này không có đường tròn nội tiếp.");
});

test("lỗi của dòng biểu đồ, nguyên tố và chất", () => {
  assert.deepEqual(
    Object.keys(
      serverErrors(toForm(CHART), [
        error("data_chart", ["labels", 1], "string_too_long", "String too long", { max_length: 60 }),
        error("data_chart", [], "value_error", "Value error, values: giá trị quá lớn."),
      ])
    ),
    ["rows.1.label", "rows"]
  );
  assert.deepEqual(
    serverErrors(toForm(FIGURES[10]), [
      error("periodic_table", ["highlighted"], "value_error", "Value error, Không có nguyên tố mang ký hiệu: Xx."),
    ]),
    { highlighted: "Không có nguyên tố mang ký hiệu: Xx." }
  );
  assert.deepEqual(
    Object.keys(
      serverErrors(toForm(FIGURES[10]), [
        error("periodic_table", ["highlighted", 0], "string_too_long", "x", { max_length: 2 }),
      ])
    ),
    ["highlighted"]
  );
});

test("mạch điện: bỏ lỗi thừa của kiểu phần tử không dùng", () => {
  const long = { max_length: 60 };
  const result = serverErrors(toForm(CIRCUIT), [
    error("circuit", ["loop", 0, "CircuitComponent", "label"], "string_too_long", "x", long),
    error("circuit", ["loop", 0, "ParallelGroup", "branches"], "missing", "Field required"),
    error("circuit", ["loop", 0, "ParallelGroup", "type"], "extra_forbidden", "Extra inputs"),
    error("circuit", ["loop", 1, "CircuitComponent", "type"], "missing", "Field required"),
    error("circuit", ["loop", 1, "ParallelGroup", "branches", 1, 0, "label"], "string_too_long", "x", long),
  ]);
  assert.deepEqual(Object.keys(result), ["loop.0.label", "loop.1.branches.1.0.label"]);
});

test("lỗi lúc vẽ không thuộc ô nào", () => {
  assert.deepEqual(
    serverErrors(toForm(INCLINE), [error(null, [], "value_error", "Không vẽ được hình này.")]),
    { "": "Không vẽ được hình này." }
  );
});
