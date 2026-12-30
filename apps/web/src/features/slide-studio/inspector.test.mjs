// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
// Test nghiệm thu, người viết code không sửa file này.
import assert from "node:assert/strict";
import test from "node:test";
import {
  getAddableParts,
  getHiddenParts,
  getHiddenTextGroups,
} from "./inspector.ts";

const makeSlide = (fields = {}) => ({
  slide_id: "s1",
  slide_number: 1,
  layout: "bullets",
  title: "Tiêu đề",
  bullets: ["Ý một"],
  left_column: [],
  right_column: [],
  speaker_notes: "Ghi chú",
  narration_script: "",
  grounding_status: "grounded",
  grounding_issues: [],
  teacher_edited: false,
  teacher_reviewed: false,
  narration_edited: false,
  source_section_ids: ["sec_01"],
  source_citations: ["Trang 1"],
  elements: [],
  ...fields,
});

test("chỉ mời thêm phần chưa có và vẽ được ở bố cục đang chọn", () => {
  assert.deepEqual(getAddableParts(makeSlide({ layout: "title" })), ["subtitle", "callout"]);
  assert.deepEqual(getAddableParts(makeSlide({ layout: "bullets", subtitle: "Phụ" })), [
    "bullets",
    "callout",
    "formula_latex",
  ]);
  assert.deepEqual(getAddableParts(makeSlide({ layout: "two_column", callout: "Nhớ" })), [
    "left_column",
    "right_column",
    "subtitle",
  ]);
  assert.ok(getAddableParts(makeSlide({ layout: "code_walkthrough" })).includes("code_block"));
  assert.ok(!getAddableParts(makeSlide({ formula_latex: "x^2" })).includes("formula_latex"));
});

test("chữ mà bố cục không vẽ ra thì vẫn có ô để sửa", () => {
  const old = { formula_latex: "a^2", code_block: "print(1)" };
  assert.deepEqual(getHiddenTextGroups(makeSlide({ layout: "bullets", ...old })), []);
  assert.deepEqual(getHiddenTextGroups(makeSlide({ layout: "title", ...old })), [
    "bullets",
    "formula",
    "code",
  ]);
  const four = ["1", "2", "3", "4"];
  assert.deepEqual(getHiddenTextGroups(makeSlide({ layout: "visual_focus", bullets: four })), [
    "bullets",
  ]);
  assert.deepEqual(
    getHiddenTextGroups(makeSlide({ layout: "visual_focus", bullets: four.slice(1) })),
    []
  );
});

test("xử lý an toàn dữ liệu cũ thiếu các trường tùy chọn", () => {
  const legacySlide = {
    slide_id: "old-1",
    slide_number: 1,
    layout: "bullets",
    title: "Bài cũ",
    speaker_notes: "",
    narration_script: "",
    grounding_status: "grounded",
    grounding_issues: [],
    teacher_edited: false,
    teacher_reviewed: false,
    narration_edited: false,
  };

  assert.deepEqual(getHiddenTextGroups(legacySlide), []);
  assert.deepEqual(getHiddenParts(legacySlide), []);
});

test("chữ còn nằm ở cột hay ở các ý mà bố cục không vẽ thì được báo", () => {
  const both = { bullets: ["a"], left_column: ["b"], right_column: [] };
  assert.deepEqual(getHiddenTextGroups(makeSlide({ layout: "bullets", ...both })), ["columns"]);
  assert.deepEqual(getHiddenTextGroups(makeSlide({ layout: "two_column", ...both })), ["bullets"]);
  const blank = { bullets: ["  "], left_column: [""], right_column: [] };
  for (const layout of ["title", "bullets", "two_column", "summary"]) {
    assert.deepEqual(getHiddenTextGroups(makeSlide({ layout, ...blank })), [], layout);
  }
});

test("phần bị ẩn gồm cả hình và khối chuyên môn", () => {
  const rich = { image_key: "hinh.png", elements: [{ type: "key_takeaways", items: ["a"] }] };
  assert.deepEqual(getHiddenParts(makeSlide({ layout: "bullets", ...rich })), []);
  assert.deepEqual(getHiddenParts(makeSlide({ layout: "visual_focus", ...rich })), ["elements"]);
  assert.deepEqual(
    getHiddenParts(makeSlide({ layout: "title", formula_latex: "a^2", code_block: "x", ...rich })),
    ["bullets", "formula", "code", "image", "elements"]
  );
  assert.deepEqual(getHiddenParts(makeSlide({ layout: "two_column", bullets: [], figure: { kind: "graph" } })), ["image"]);
  // Chưa có hình thì không có gì để báo.
  assert.deepEqual(getHiddenParts(makeSlide({ layout: "two_column", bullets: [], image_hint: "Đồ thị" })), []);
});
