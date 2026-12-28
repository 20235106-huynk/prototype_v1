// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { fitSlide } from "../fit-slide.ts";

const fit = (elements, slide = {}) =>
  fitSlide(
    {
      slide_number: 1,
      layout: "bullets",
      title: "Tìm kiếm nhị phân",
      bullets: [],
      left_column: [],
      right_column: [],
      source_citations: [],
      elements,
      ...slide,
    },
    { deckTitle: "Tin học 11", showCitations: true, showImagePlaceholder: false, reserveSubtitleSpace: false }
  );
const code = (lines, width = 20) => ({
  type: "code_spotlight",
  language: "python",
  code: Array(lines).fill("x".repeat(width)).join("\n"),
});
const long = "Thuật toán chạy nhanh với dữ liệu lớn nhưng cần thêm bộ nhớ ".repeat(6).trim();

test("code 14 dòng vẫn dễ đọc", () => {
  assert.equal(fit([code(14)]).tooDense, false);
});

test("code quá dài bị báo là khó đọc", () => {
  assert.equal(fit([code(60)]).tooDense, true);
});

test("dòng code quá dài làm khối cao hơn", () => {
  assert.ok(fit([code(14, 400)]).bodyScale < fit([code(14)]).bodyScale);
});

test("các khối ngắn giữ cỡ chữ lớn nhất", () => {
  const nodes = ["a", "b", "c"].map((id) => ({ id, label: "Máy chủ" }));
  const chips = { type: "complexity_chips", time_complexity: "O(n)", space_complexity: "O(1)" };
  for (const element of [
    { type: "io_trace", input: "5 3", output: "8" },
    { type: "flow_diagram", nodes },
    { ...chips, pros: ["Nhanh"], tradeoffs: ["Tốn bộ nhớ"] },
  ]) {
    const result = fit([element], { bullets: ["Ý một", "Ý hai"] });
    assert.equal(result.bodyScale, 1, element.type);
    assert.equal(result.tooDense, false, element.type);
  }
});

test("các khối quá dài bị báo là khó đọc", () => {
  const nodes = [..."abcde"].map((id) => ({ id, label: long.slice(0, 160), sublabel: long.slice(0, 160) }));
  const lines = Array(30).fill("1 2 3").join("\n");
  for (const element of [
    { type: "io_trace", input: lines, output: lines },
    { type: "flow_diagram", nodes, direction: "vertical" },
    {
      type: "complexity_chips",
      time_complexity: "O(n)",
      space_complexity: "O(1)",
      pros: Array(6).fill(long),
      tradeoffs: Array(6).fill(long),
    },
  ]) {
    assert.equal(fit([element]).tooDense, true, element.type);
  }
});
