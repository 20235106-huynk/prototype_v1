// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { formatClock, indexAfterKey, isAnswerKey, toAudienceDeck, uncheckedSlides } from "./presenting.ts";

const slide = (number, fields = {}) => ({
  slide_id: "s" + number,
  slide_number: number,
  title: "Tên " + number,
  bullets: ["Ý"],
  image_url: "https://x/" + number,
  speaker_notes: "BÍ MẬT ghi chú",
  narration_script: "BÍ MẬT lời đọc",
  grounding_status: "grounded",
  grounding_issues: ["BÍ MẬT ý cần xem"],
  teacher_reviewed: false,
  previous_slide: { speaker_notes: "BÍ MẬT bản cũ" },
  ...fields,
});
const deck = (...slides) => ({ deck_title: "Bộ", theme: { name: "academic_dark" }, slides });

test("cửa sổ học sinh không nhận ghi chú hay thông tin riêng của giáo viên", () => {
  const source = deck(slide(1), slide(2));
  const before = JSON.stringify(source);

  const audience = toAudienceDeck(source);

  assert.doesNotMatch(JSON.stringify(audience), /BÍ MẬT/);
  assert.equal(audience.deck_title, "Bộ");
  assert.deepEqual(
    audience.slides.map((s) => [s.slide_id, s.title, s.bullets, s.image_url]),
    [
      ["s1", "Tên 1", ["Ý"], "https://x/1"],
      ["s2", "Tên 2", ["Ý"], "https://x/2"],
    ]
  );
  assert.equal(JSON.stringify(source), before);
});

test("phím và bút trình chiếu", () => {
  for (const key of ["ArrowRight", "ArrowDown", " ", "PageDown"]) {
    assert.equal(indexAfterKey(key, 0, 3), 1, key);
    assert.equal(indexAfterKey(key, 2, 3), 2, key);
  }
  for (const key of ["ArrowLeft", "ArrowUp", "PageUp"]) {
    assert.equal(indexAfterKey(key, 2, 3), 1, key);
    assert.equal(indexAfterKey(key, 0, 3), 0, key);
  }
  assert.equal(indexAfterKey("Home", 2, 3), 0);
  assert.equal(indexAfterKey("End", 0, 3), 2);
  for (const key of ["a", "Escape", "Tab", "Enter"]) assert.equal(indexAfterKey(key, 1, 3), null, key);
});

test("chỉ nhắc slide cần kiểm tra mà giáo viên chưa xác nhận", () => {
  const source = deck(
    slide(1),
    slide(2, { grounding_status: "needs_review" }),
    slide(3, { grounding_status: "needs_review", teacher_reviewed: true }),
    slide(4, { grounding_status: "manual" }),
    slide(5, { grounding_status: "needs_review" })
  );
  assert.deepEqual(uncheckedSlides(source), [2, 5]);
});

test("đồng hồ", () => {
  assert.equal(formatClock(0), "00:00");
  assert.equal(formatClock(309.8), "05:09");
  assert.equal(formatClock(3723), "1:02:03");
});

test("phím A hiện đáp án, không trùng phím chuyển slide", () => {
  for (const key of ["a", "A"]) {
    assert.equal(isAnswerKey(key), true);
    assert.equal(indexAfterKey(key, 1, 3), null);
  }
  for (const key of [" ", "ArrowRight", "Enter", "b", ""]) assert.equal(isAnswerKey(key), false, key);
});
