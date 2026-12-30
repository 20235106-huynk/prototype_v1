// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
// Test nghiệm thu, người viết code không sửa file này.
import assert from "node:assert/strict";
import test from "node:test";
import { listOf, moveLineDown, moveLineUp } from "./slide-text.ts";

const SLIDE = {
  title: "Đồ thị",
  bullets: ["Một", "Hai", "Ba"],
  left_column: ["Trái"],
  right_column: [],
  elements: [
    { type: "key_takeaways", title: null, items: ["Ý A", "Ý B"] },
    { type: "mini_quiz", question: "Hỏi?", options: ["A", "B", "C"], correct_index: 1 },
    { type: "stat_cards", items: [{ value: "1", label: "x" }, { value: "2", label: "y" }] },
  ],
};

test("đưa ý lên và xuống, không đổi slide gốc", () => {
  assert.deepEqual(moveLineDown(SLIDE, "bullets.0").bullets, ["Hai", "Một", "Ba"]);
  assert.deepEqual(moveLineUp(SLIDE, "bullets.2").bullets, ["Một", "Ba", "Hai"]);
  assert.deepEqual(SLIDE.bullets, ["Một", "Hai", "Ba"]);
});

test("ở đầu, ở cuối hoặc không thuộc danh sách thì giữ nguyên đúng slide cũ", () => {
  assert.equal(moveLineUp(SLIDE, "bullets.0"), SLIDE);
  assert.equal(moveLineDown(SLIDE, "bullets.2"), SLIDE);
  assert.equal(moveLineDown(SLIDE, "left_column.0"), SLIDE);
  assert.equal(moveLineDown(SLIDE, "title"), SLIDE);
  assert.equal(moveLineUp(SLIDE, "elements.0.items.0"), SLIDE);
  assert.equal(moveLineDown(SLIDE, "elements.0.items.1"), SLIDE);
});

test("đổi chỗ được mục trong khối, kể cả khi con trỏ ở một ô của mục", () => {
  assert.deepEqual(moveLineDown(SLIDE, "elements.0.items.0").elements[0].items, ["Ý B", "Ý A"]);
  const cards = moveLineUp(SLIDE, "elements.2.items.1.label");
  assert.deepEqual(cards.elements[2].items.map((item) => item.value), ["2", "1"]);
  assert.equal(cards.elements[0], SLIDE.elements[0]);
});

test("đổi chỗ đáp án thì đáp án đúng đi theo chữ của nó", () => {
  const answer = (slide) => slide.elements[1].options[slide.elements[1].correct_index];
  for (const next of [
    moveLineDown(SLIDE, "elements.1.options.0"),
    moveLineUp(SLIDE, "elements.1.options.1"),
    moveLineDown(SLIDE, "elements.1.options.1"),
    moveLineUp(SLIDE, "elements.1.options.2"),
  ]) {
    assert.notDeepEqual(next.elements[1].options, SLIDE.elements[1].options);
    assert.equal(answer(next), "B");
  }
});

test("listOf cho biết còn đưa lên, đưa xuống được không", () => {
  const can = (path) => {
    const list = listOf(SLIDE, path);
    return [list.canMoveUp, list.canMoveDown];
  };
  assert.deepEqual(can("bullets.0"), [false, true]);
  assert.deepEqual(can("bullets.1"), [true, true]);
  assert.deepEqual(can("bullets.2"), [true, false]);
  assert.deepEqual(can("left_column.0"), [false, false]);
  assert.deepEqual(can("elements.0.items.0"), [false, true]);
  assert.deepEqual(can("elements.2.items.1.label"), [true, false]);
});
