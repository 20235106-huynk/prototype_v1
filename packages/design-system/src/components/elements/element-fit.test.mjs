// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { fitSlide } from "../fit-slide.ts";

const options = {
  deckTitle: "Vật lý 10",
  showCitations: true,
  showImagePlaceholder: false,
  reserveSubtitleSpace: false,
};
const fit = (slide) =>
  fitSlide(
    {
      slide_number: 1,
      layout: "bullets",
      title: "Định luật II Newton",
      bullets: [],
      left_column: [],
      right_column: [],
      source_citations: [],
      ...slide,
    },
    options
  );

const long = "Hợp lực tác dụng lên vật làm vật thu gia tốc cùng hướng với hợp lực ".repeat(7).trim();
const ELEMENTS = {
  theorem_box: [
    { type: "theorem_box", kind: "law", title: "Newton II", hypothesis: "Vật chịu lực", conclusion: "$F = ma$" },
    { type: "theorem_box", kind: "law", title: "Newton II", hypothesis: long, conclusion: long, formula_latex: "F = ma" },
  ],
  formula_legend: [
    { type: "formula_legend", formula_latex: "F = ma", items: [{ symbol: "F", meaning: "Lực", unit: "N" }] },
    {
      type: "formula_legend",
      formula_latex: "F = ma",
      caption: long,
      items: Array(8).fill({ symbol: "F", meaning: long, unit: "N" }),
    },
  ],
  step_derivation: [
    { type: "step_derivation", steps: [{ expression: "2x = 4", is_latex: true }, { expression: "x = 2", is_latex: true }] },
    { type: "step_derivation", title: "Giải", steps: Array(8).fill({ expression: long, note: long }) },
  ],
  pitfall_alert: [
    { type: "pitfall_alert", title: "Đơn vị", mistake: "Quên đổi đơn vị", fix: "Đổi về SI" },
    { type: "pitfall_alert", title: "Đơn vị", mistake: long, fix: long },
  ],
};
const bullets = ["Ôn bài cũ", "Vào bài mới"];

for (const [type, [short, big]] of Object.entries(ELEMENTS)) {
  test(`${type}: khối ngắn kèm hai ý vẫn giữ cỡ chữ lớn nhất`, () => {
    const result = fit({ elements: [short], bullets });
    assert.equal(result.bodyScale, 1);
    assert.equal(result.tooDense, false);
  });
  test(`${type}: khối dài làm chữ nhỏ lại và bị báo là khó đọc`, () => {
    const result = fit({ elements: Array(4).fill(big), bullets });
    assert.ok(result.bodyScale < 0.75, String(result.bodyScale));
    assert.equal(result.tooDense, true);
  });
}

test("slide chỉ có khối dài vẫn bị báo là khó đọc", () => {
  assert.equal(fit({ elements: Array(3).fill(ELEMENTS.pitfall_alert[1]) }).tooDense, true);
});

test("không có khối thì kết quả y như cũ", () => {
  assert.deepEqual(fit({ bullets, elements: [] }), fit({ bullets }));
});

test("bố cục không vẽ khối thì khối không làm chữ nhỏ lại", () => {
  const elements = [ELEMENTS.step_derivation[1]];
  for (const layout of ["title", "two_column", "visual_focus"]) {
    const slide = { layout, bullets, left_column: bullets, right_column: bullets };
    assert.deepEqual(fit({ ...slide, elements }), fit(slide), layout);
  }
});

test("khối chưa có bản vẽ không chiếm chỗ", () => {
  const elements = [{ type: "code_spotlight", code: "x\n".repeat(60), language: "python" }];
  assert.deepEqual(fit({ bullets, elements }), fit({ bullets }));
});

const latexSteps = (...expressions) => ({
  type: "step_derivation",
  steps: expressions.map((expression) => ({ expression, is_latex: true, note: "Biến đổi hai vế" })),
});

test("bài giải năm bước có phân số vẫn dễ đọc", () => {
  const frac = String.raw`x = \frac{-b + c}{2a}`;
  const result = fit({ elements: [latexSteps("2x = 4", frac, frac, "x = 2", frac)] });
  assert.equal(result.tooDense, false);
  assert.ok(result.bodyScale >= 0.8, String(result.bodyScale));
});

test("công thức của một bước phải thu quá nhỏ thì bị báo là khó đọc", () => {
  const long = Array(40).fill("x + y").join(" + ");
  assert.equal(fit({ elements: [latexSteps(long)] }).tooDense, true);
});
