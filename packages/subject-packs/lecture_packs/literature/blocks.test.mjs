// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import {
  checklistHeight,
  checklistProblems,
  checklistText,
  isChecklist,
  newChecklist,
} from "./checklist.ts";
import {
  excerptHeight,
  excerptProblems,
  excerptText,
  isExcerpt,
  markLine,
  newExcerpt,
} from "./excerpt.ts";

const SAMPLES = JSON.parse(readFileSync(new URL("./samples.json", import.meta.url), "utf8"));
const [POEM] = SAMPLES["literature.annotated_excerpt"].valid;
const [LIST] = SAMPLES["literature.checklist"].valid;

test("nhận đúng dữ liệu mẫu dùng chung với máy chủ", () => {
  for (const item of SAMPLES["literature.annotated_excerpt"].valid) assert.ok(isExcerpt(item));
  for (const item of SAMPLES["literature.checklist"].valid) assert.ok(isChecklist(item));
  assert.equal(isExcerpt(LIST), false);
  assert.equal(isChecklist(POEM), false);
  assert.equal(isExcerpt({ type: POEM.type, lines: "một chuỗi", notes: [] }), false);
  assert.equal(isExcerpt({ type: POEM.type, lines: ["a"], notes: [null] }), false);
});

test("chỗ máy chủ sẽ từ chối thì báo ngay lúc sửa, đúng ô", () => {
  assert.deepEqual(excerptProblems(POEM), []);
  assert.deepEqual(checklistProblems(LIST), []);
  for (const item of SAMPLES["literature.annotated_excerpt"].invalid) {
    assert.ok(isExcerpt(item), "đang sửa dở vẫn phải mở được khung sửa");
    assert.ok(excerptProblems(item).length > 0);
  }
  for (const item of SAMPLES["literature.checklist"].invalid) {
    assert.ok(isChecklist(item));
    assert.ok(checklistProblems(item).length > 0);
  }
  const lost = { ...POEM, notes: [{ target: "không có", text: "x" }] };
  assert.equal(excerptProblems(lost)[0].path, "notes.0.target");
});

test("khối mới mở được và có chữ mẫu", () => {
  assert.ok(isExcerpt(newExcerpt()) && excerptProblems(newExcerpt()).length === 0);
  assert.ok(isChecklist(newChecklist()) && checklistProblems(newChecklist()).length === 0);
});

test("tô đúng cụm từ được chú giải, không phân biệt hoa thường", () => {
  const notes = [{ target: "Vàng óng", text: "" }, { target: "cánh đồng", text: "" }];
  assert.deepEqual(markLine("Nắng lên vàng óng cánh đồng", notes), [
    { text: "Nắng lên ", note: null },
    { text: "vàng óng", note: 0 },
    { text: " ", note: null },
    { text: "cánh đồng", note: 1 },
  ]);
  assert.deepEqual(markLine("Không có gì", notes), [{ text: "Không có gì", note: null }]);
  // Hai chú giải chồng nhau: giữ đủ chữ, không lặp chữ.
  const crossing = markLine("a b c", [{ target: "a b", text: "" }, { target: "b c", text: "" }]);
  assert.equal(crossing.map((part) => part.text).join(""), "a b c");
  assert.equal(markLine("", notes).map((part) => part.text).join(""), "");
  assert.equal(markLine("abc", [{ target: "", text: "" }]).length, 1);
});

test("chữ thường của khối có đủ nội dung", () => {
  const text = excerptText(POEM).join("\n");
  for (const words of ["Bài ca mùa gặt", "Nắng lên vàng óng cánh đồng", "Từ láy gợi màu lúa chín"]) {
    assert.ok(text.includes(words));
  }
  assert.ok(checklistText(LIST).includes("Có câu chủ đề"));
});

test("khối dài hơn hoặc hẹp hơn thì không thấp hơn", () => {
  const longer = { ...POEM, lines: [...POEM.lines, ...POEM.lines] };
  assert.ok(excerptHeight(longer, 1600) > excerptHeight(POEM, 1600));
  assert.ok(excerptHeight(POEM, 500) >= excerptHeight(POEM, 1600));
  const more = { ...LIST, items: [...LIST.items, ...LIST.items] };
  assert.ok(checklistHeight(more, 1600) > checklistHeight(LIST, 1600));
  assert.ok(checklistHeight(LIST, 300) >= checklistHeight(LIST, 1600));
});
