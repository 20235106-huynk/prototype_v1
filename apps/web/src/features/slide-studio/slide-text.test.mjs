// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import {
  addPart,
  addToList,
  emptyRule,
  joinLineUp,
  listOf,
  moveLineUp,
  removeFromList,
  replaceLine,
  textLabel,
  writeText,
} from "./slide-text.ts";

const SLIDE = {
  title: "Đồ thị",
  subtitle: "Mô tả",
  bullets: ["Một", "Hai"],
  left_column: ["Trái"],
  right_column: [],
  elements: [
    { type: "key_takeaways", title: null, items: ["Ý A", "Ý B"] },
    { type: "mini_quiz", question: "Hỏi?", options: ["A", "B", "C", "D"], correct_index: 3 },
    { type: "stat_cards", items: [{ value: "1", label: "x" }, { value: "2", label: "y" }] },
  ],
};

test("sửa đúng chỗ và không đụng phần khác", () => {
  assert.equal(writeText(SLIDE, "title", "Mới").title, "Mới");
  assert.deepEqual(writeText(SLIDE, "bullets.1", "Ba").bullets, ["Một", "Ba"]);
  assert.equal(writeText(SLIDE, "subtitle", "").subtitle, null);
  const next = writeText(SLIDE, "elements.2.items.1.label", "z");
  assert.equal(next.elements[2].items[1].label, "z");
  assert.equal(next.elements[0], SLIDE.elements[0]);
  assert.equal(SLIDE.elements[2].items[1].label, "y");
});

test("xóa hết chữ: ô bắt buộc giữ chữ cũ, ô tùy chọn bỏ trống, ý thì bỏ cả dòng", () => {
  assert.equal(emptyRule(SLIDE, "title"), "keep");
  assert.equal(emptyRule(SLIDE, "subtitle"), "clear");
  assert.equal(emptyRule(SLIDE, "bullets.0"), "remove");
  assert.equal(emptyRule(SLIDE, "elements.0.title"), "clear");
  assert.equal(emptyRule(SLIDE, "elements.0.items.0"), "remove");
  assert.equal(emptyRule(SLIDE, "elements.2.items.0.value"), "keep");
  const oneLeft = { ...SLIDE, elements: [{ type: "key_takeaways", items: ["Ý A"] }] };
  assert.equal(emptyRule(oneLeft, "elements.0.items.0"), "keep");
});

test("Enter tách dòng, không vượt số mục cho phép", () => {
  assert.deepEqual(replaceLine(SLIDE, "bullets.0", ["M", "ột"]).bullets, ["M", "ột", "Hai"]);
  assert.deepEqual(replaceLine(SLIDE, "elements.0.items.1", ["Ý", "B"]).elements[0].items, ["Ý A", "Ý", "B"]);
  assert.notEqual(replaceLine(SLIDE, "elements.0.items.1", ["Ý B", ""]).elements[0].items[2], "");
  assert.equal(replaceLine(SLIDE, "title", ["a", "b"]), null);
  assert.equal(replaceLine(SLIDE, "elements.1.options.0", ["a", "b"]), null);
  const full = { ...SLIDE, bullets: Array(8).fill("x") };
  assert.equal(replaceLine(full, "bullets.0", ["a", "b"]), null);
  assert.equal(addToList(full, "bullets.0"), null);
});

test("thêm, xóa, đưa lên", () => {
  assert.deepEqual(addToList(SLIDE, "bullets.0").slide.bullets, ["Một", "", "Hai"]);
  assert.equal(addToList(SLIDE, "bullets.0").path, "bullets.1");
  assert.equal(addToList(SLIDE, "elements.2.items.0.label").path, "elements.2.items.2.label");
  assert.deepEqual(removeFromList(SLIDE, "bullets.0").bullets, ["Hai"]);
  assert.equal(removeFromList(SLIDE, "elements.1.options.0").elements[1].correct_index, 2);
  assert.equal(removeFromList(SLIDE, "elements.2.items.0.label"), SLIDE, "đã ở số thẻ ít nhất");
  assert.deepEqual(moveLineUp(SLIDE, "bullets.1").bullets, ["Hai", "Một"]);
  assert.equal(moveLineUp(SLIDE, "bullets.0"), SLIDE);
  assert.equal(listOf(SLIDE, "title"), null);
});

test("thêm phần mới từ cột phải", () => {
  assert.deepEqual(addPart(SLIDE, "bullets").slide.bullets, ["Một", "Hai", ""]);
  assert.equal(addPart(SLIDE, "bullets").path, "bullets.2");
  assert.ok(addPart(SLIDE, "callout").slide.callout);
  assert.equal(addPart({ ...SLIDE, bullets: Array(8).fill("x") }, "bullets"), null);
});

test("Backspace ở đầu dòng nối vào dòng trên", () => {
  const joined = joinLineUp(SLIDE, "bullets.1", "Hai");
  assert.deepEqual(joined.slide.bullets, ["MộtHai"]);
  assert.deepEqual([joined.path, joined.caret], ["bullets.0", 3]);
  assert.equal(joinLineUp(SLIDE, "bullets.0", "Một"), null);
  assert.equal(joinLineUp(SLIDE, "title", "x"), null);
});

test("tên đọc cho trình đọc màn hình", () => {
  assert.equal(textLabel(SLIDE, "title"), "Tiêu đề");
  assert.equal(textLabel(SLIDE, "bullets.1"), "Ý 2");
  assert.equal(textLabel(SLIDE, "elements.0.items.0"), "Ý 1");
  assert.equal(textLabel(SLIDE, "elements.2.items.1.label"), "Thẻ 2, nhãn");
});
