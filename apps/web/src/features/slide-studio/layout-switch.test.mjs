// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
// Test nghiệm thu, người viết code không sửa file này.
import assert from "node:assert/strict";
import test from "node:test";
import { canRevertLayout, switchSlideLayout } from "./layout-switch.ts";

const LAYOUTS = ["title", "bullets", "two_column", "image_split", "visual_focus", "formula_walkthrough", "code_walkthrough", "summary"];
const make = (fields = {}) => ({
  slide_id: "s1",
  layout: "bullets",
  title: "Tiêu đề",
  bullets: [],
  left_column: [],
  right_column: [],
  ...fields,
});
const apply = (slide, layout) => ({ ...slide, ...switchSlideLayout(slide, layout).after });
const texts = (slide) => [...slide.bullets, ...slide.left_column, ...slide.right_column].filter((line) => line.trim());

test("sang hai cột thì chia đôi các ý, cột trái nhận phần lẻ", () => {
  const slide = make({ bullets: ["a", "b", "c", "d", "e"] });
  assert.deepEqual(switchSlideLayout(slide, "two_column"), {
    slideId: "s1",
    before: { layout: "bullets", bullets: ["a", "b", "c", "d", "e"], left_column: [], right_column: [] },
    after: { layout: "two_column", bullets: [], left_column: ["a", "b", "c"], right_column: ["d", "e"] },
  });
  assert.deepEqual(slide.bullets, ["a", "b", "c", "d", "e"], "không sửa slide đưa vào");
  const one = apply(make({ bullets: ["a"] }), "two_column");
  assert.deepEqual([one.left_column, one.right_column], [["a"], []]);
});

test("rời hai cột thì gộp lại thành các ý", () => {
  const slide = make({ layout: "two_column", left_column: ["a", "b"], right_column: ["c"] });
  for (const layout of LAYOUTS.filter((name) => name !== "two_column")) {
    const next = apply(slide, layout);
    assert.deepEqual([next.bullets, next.left_column, next.right_column], [["a", "b", "c"], [], []], layout);
  }
});

test("chỗ đến đã có chữ thì giữ nguyên cả hai bên, không trộn", () => {
  const both = { bullets: ["a"], left_column: ["b"], right_column: [] };
  assert.deepEqual(switchSlideLayout(make(both), "two_column").after, { layout: "two_column", ...both });
  assert.deepEqual(switchSlideLayout(make({ layout: "two_column", ...both }), "bullets").after, { layout: "bullets", ...both });
});

test("dòng trống không tính là chữ và không được mang theo", () => {
  const split = apply(make({ bullets: ["a", " ", "b"], left_column: [""], right_column: ["  "] }), "two_column");
  assert.deepEqual([split.bullets, split.left_column, split.right_column], [[], ["a"], ["b"]]);
  const merged = apply(make({ layout: "two_column", bullets: [""], left_column: ["a", ""], right_column: ["b"] }), "summary");
  assert.deepEqual([merged.bullets, merged.left_column, merged.right_column], [["a", "b"], [], []]);
});

test("gộp quá tám ý thì giữ nguyên hai cột, vì máy chủ chỉ nhận tám", () => {
  const columns = { left_column: ["1", "2", "3", "4", "5"], right_column: ["6", "7", "8", "9"] };
  const next = apply(make({ layout: "two_column", ...columns }), "bullets");
  assert.deepEqual([next.bullets, next.left_column, next.right_column], [[], columns.left_column, columns.right_column]);
});

test("mọi cặp bố cục đều không làm mất chữ nào", () => {
  for (const from of LAYOUTS) {
    for (const to of LAYOUTS) {
      for (const fields of [
        { bullets: ["a", "b", "c"] },
        { left_column: ["a"], right_column: ["b", "c"] },
        { bullets: ["a"], left_column: ["b"], right_column: ["c"] },
      ]) {
        const next = apply(make({ layout: from, ...fields }), to);
        assert.equal(next.layout, to);
        assert.deepEqual(texts(next).sort(), ["a", "b", "c"], from + " → " + to);
      }
    }
  }
});

test("chọn lại đúng bố cục đang dùng thì không đổi gì", () => {
  const change = switchSlideLayout(make({ bullets: ["a"], left_column: ["b"] }), "bullets");
  assert.deepEqual(change.after, change.before);
});

test("chỉ mời quay lại khi slide vẫn đúng như lúc vừa đổi bố cục", () => {
  const slide = make({ bullets: ["a", "b"] });
  const change = switchSlideLayout(slide, "two_column");
  const changed = { ...slide, ...change.after };
  assert.equal(canRevertLayout(changed, change), true);
  // Tự lưu trả về bản sao có chữ y hệt, sửa tiêu đề thì không ảnh hưởng tới chữ bị chia.
  assert.equal(canRevertLayout(JSON.parse(JSON.stringify({ ...changed, title: "Mới" })), change), true);
  assert.equal(canRevertLayout({ ...changed, left_column: ["a sửa"] }, change), false);
  assert.equal(canRevertLayout(slide, change), false);
  assert.equal(canRevertLayout({ ...changed, slide_id: "s2" }, change), false);
  assert.equal(canRevertLayout(changed, null), false);
  assert.equal(canRevertLayout(slide, switchSlideLayout(slide, "bullets")), false, "chưa đổi gì");
});
