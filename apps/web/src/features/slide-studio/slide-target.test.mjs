// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
// Test nghiệm thu, người viết code không sửa file này.
import assert from "node:assert/strict";
import test from "node:test";
import { resolveTarget, targetOfText } from "./slide-target.ts";

const slide = { slide_id: "s1", layout: "bullets", elements: [{ type: "key_takeaways", items: ["a"] }, { type: "mini_quiz" }] };

test("chữ trong khối thuộc về khối đó, chữ khác thuộc về slide", () => {
  assert.deepEqual(targetOfText("elements.1.options.0"), { kind: "element", index: 1 });
  assert.deepEqual(targetOfText("elements.0.title"), { kind: "element", index: 0 });
  for (const path of ["title", "bullets.2", "left_column.0", "formula_latex", "callout"]) {
    assert.deepEqual(targetOfText(path), { kind: "slide" }, path);
  }
});

test("khối đã bị xóa hay hoàn tác mất thì quay về phần chung", () => {
  assert.deepEqual(resolveTarget(slide, { kind: "element", index: 1 }), { kind: "element", index: 1 });
  assert.deepEqual(resolveTarget(slide, { kind: "element", index: 2 }), { kind: "slide" });
  assert.deepEqual(resolveTarget({ ...slide, elements: undefined }, { kind: "element", index: 0 }), { kind: "slide" });
});

test("khối và hình đang bị bố cục ẩn vẫn chọn được để sửa", () => {
  const hidden = { ...slide, layout: "title" };
  assert.deepEqual(resolveTarget(hidden, { kind: "element", index: 0 }), { kind: "element", index: 0 });
  assert.deepEqual(resolveTarget(hidden, { kind: "image" }), { kind: "image" });
  assert.deepEqual(resolveTarget(hidden, { kind: "slide" }), { kind: "slide" });
});
