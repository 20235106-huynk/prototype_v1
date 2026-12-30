// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
// Test nghiệm thu, người viết code không sửa file này.
import assert from "node:assert/strict";
import test from "node:test";
import { isNewSlide } from "./deck-actions.ts";
import {
  EMPTY_HISTORY,
  MAX_STEPS,
  rebaseHistory,
  recordChange,
  redo,
  remapSlideIds,
  undo,
} from "./deck-history.ts";
import { savedSlideIds } from "./deck-draft.ts";

const slide = (id, fields = {}) => ({
  slide_id: id,
  slide_number: 1,
  title: "Tên " + id,
  bullets: ["Một", "Hai"],
  left_column: [],
  right_column: [],
  elements: [],
  callout: null,
  image_url: id + "?1",
  image_key: id + ".png",
  ...fields,
});
const deck = (...slides) => ({
  deck_title: "Bộ",
  theme: { name: "academic_dark" },
  slides: slides.map((item, index) => ({ ...item, slide_number: index + 1 })),
});
const edit = (from, index, fields) => ({
  ...from,
  slides: from.slides.map((item, i) => (i === index ? { ...item, ...fields } : item)),
});
const START = deck(slide("a"), slide("b"));
const free = (saved = START) => ({
  savedIds: new Set(saved.slides.map((item) => item.slide_id)),
  isLocked: () => false,
});
/** Ghi lần lượt nhiều bản, mỗi bản cách nhau đủ lâu để là một bước riêng. */
const record = (...decks) =>
  decks.slice(1).reduce(
    (history, next, i) => recordChange(history, decks[i], next, (i + 1) * 10_000),
    EMPTY_HISTORY
  );

test("hoàn tác rồi làm lại trở về đúng nội dung, và cho biết slide nào đổi", () => {
  const next = edit(START, 1, { title: "Mới" });
  const back = undo(record(START, next), next, free());
  assert.equal(back.status, "done");
  assert.equal(back.deck.slides[1].title, "Tên b");
  assert.equal(back.slideId, "b");
  const again = redo(back.history, back.deck, free());
  assert.equal(again.deck.slides[1].title, "Mới");
  assert.equal(redo(again.history, again.deck, free()).status, "empty");
  assert.equal(undo(EMPTY_HISTORY, START, free()).status, "empty");
});

test("gõ liền trong một ô là một bước, đổi ô, đổi số dòng hoặc nghỉ lâu là bước mới", () => {
  const one = edit(START, 0, { bullets: ["Một a", "Hai"] });
  const two = edit(START, 0, { bullets: ["Một ab", "Hai"] });
  let history = recordChange(EMPTY_HISTORY, START, one, 1000);
  history = recordChange(history, one, two, 1500);
  assert.equal(history.past.length, 1);
  assert.equal(undo(history, two, free()).deck.slides[0].bullets[0], "Một");

  const other = edit(two, 0, { bullets: ["Một ab", "Hai b"] });
  assert.equal(recordChange(history, two, other, 1600).past.length, 2);
  const split = edit(two, 0, { bullets: ["Một ab", "", "Hai"] });
  assert.equal(recordChange(history, two, split, 1600).past.length, 2);
  const later = edit(two, 0, { bullets: ["Một abc", "Hai"] });
  assert.equal(recordChange(history, two, later, 5000).past.length, 2);
  // Mỗi phím gõ kéo dài thời gian gộp, tính từ phím gần nhất.
  assert.equal(recordChange(history, two, later, 2200).past.length, 1);
});

test("gõ sau khi hoàn tác thì bỏ phần làm lại, và không gộp vào bước cũ", () => {
  const one = edit(START, 0, { title: "1" });
  const two = edit(START, 0, { title: "2" });
  const back = undo(record(START, one, two), two, free());
  const three = edit(back.deck, 0, { title: "3" });
  const history = recordChange(back.history, back.deck, three, 20_001);
  assert.equal(redo(history, three, free()).status, "empty");
  assert.equal(undo(history, three, free()).deck.slides[0].title, "1");
});

test("không đổi gì thì không thành bước, và số bước có giới hạn", () => {
  assert.equal(recordChange(EMPTY_HISTORY, START, edit(START, 0, {}), 1).past.length, 0);
  const decks = Array.from({ length: MAX_STEPS + 6 }, (_, i) => edit(START, 0, { title: "t" + i }));
  assert.equal(record(...decks).past.length, MAX_STEPS);
});

test("hình và tiếng của máy chủ không bị hoàn tác", () => {
  const next = edit(START, 0, { title: "Mới" });
  const now = edit(next, 0, { image_url: "a?2", image_key: "khac.png" });
  const back = undo(record(START, next), now, free());
  assert.equal(back.deck.slides[0].title, "Tên a");
  assert.equal(back.deck.slides[0].image_url, "a?2");
  assert.equal(back.deck.slides[0].image_key, "khac.png");
});

test("đổi chỗ, đổi tên bộ và đổi màu cũng hoàn tác được", () => {
  const moved = deck(slide("b"), slide("a"));
  const back = undo(record(START, moved), moved, free());
  assert.deepEqual(back.deck.slides.map((s) => [s.slide_id, s.slide_number]), [["a", 1], ["b", 2]]);
  const colored = { ...START, deck_title: "Khác", theme: { name: "modern_light" } };
  const plain = undo(record(START, colored), colored, free()).deck;
  assert.equal(plain.theme.name, "academic_dark");
  assert.equal(plain.deck_title, "Bộ");
});

test("xóa slide chưa kịp lưu thì lấy lại nguyên slide, kể cả hình", () => {
  const removed = deck(slide("a"));
  const back = undo(record(START, removed), removed, free());
  assert.equal(back.deck.slides[1].slide_id, "b");
  assert.equal(back.deck.slides[1].image_key, "b.png");
});

test("xóa slide đã lưu thì lấy lại thành slide mới, các bước khác theo mã mới", () => {
  const edited = edit(START, 1, { title: "Đã sửa" });
  const removed = deck(slide("a"));
  const back = undo(record(START, edited, removed), removed, free(removed));
  const id = back.deck.slides[1].slide_id;
  assert.ok(isNewSlide(id));
  assert.equal(back.slideId, id);
  assert.equal(back.deck.slides[1].title, "Đã sửa");
  assert.equal(back.deck.slides[1].image_key, null);
  const more = undo(back.history, back.deck, free(removed));
  assert.equal(more.deck.slides[1].slide_id, id);
  assert.equal(more.deck.slides[1].title, "Tên b");
  const again = redo(redo(more.history, more.deck, free(removed)).history, back.deck, free(removed));
  assert.deepEqual(again.deck.slides.map((s) => s.slide_id), ["a"]);
});

test("slide đang được AI xử lý thì không hoàn tác và giữ nguyên lịch sử", () => {
  const next = edit(START, 1, { title: "Mới" });
  const history = record(START, next);
  const locked = undo(history, next, { ...free(), isLocked: (id) => id === "b" });
  assert.equal(locked.status, "locked");
  assert.equal(undo(history, next, { ...free(), isLocked: (id) => id === "a" }).status, "done");
  const removed = deck(slide("a"));
  const added = redo(undo(record(removed, START), START, free()).history, removed, free());
  assert.equal(added.status, "done");
  assert.equal(
    undo(record(removed, START), START, { ...free(), isLocked: (id) => id === "b" }).status,
    "locked"
  );
});

test("AI viết lại một slide thì hoàn tác việc cũ không xóa kết quả của AI", () => {
  const typed = edit(START, 0, { title: "Tôi gõ" });
  const both = edit(typed, 1, { title: "Tôi gõ b" });
  const byAi = edit(both, 1, { title: "AI viết", bullets: ["AI"] });
  const history = rebaseHistory(record(START, typed, both), both, byAi);
  const back = undo(history, byAi, free());
  // Bước sửa tiêu đề slide b không còn gì để lùi, nên lùi thẳng tới bước trước đó.
  assert.equal(back.status, "done");
  assert.equal(back.deck.slides[0].title, "Tên a");
  assert.equal(back.deck.slides[1].title, "AI viết");
  assert.deepEqual(back.deck.slides[1].bullets, ["AI"]);
});

test("máy chủ đổi danh sách slide thì bỏ lịch sử, không đổi gì thì giữ", () => {
  const next = edit(START, 0, { title: "Mới" });
  const history = record(START, next);
  assert.equal(rebaseHistory(history, next, deck(slide("x"))).past.length, 0);
  assert.equal(rebaseHistory(history, next, { ...next }).past.length, 1);
});

test("lưu xong slide mới thì lịch sử dùng mã thật", () => {
  const added = deck(slide("a"), slide("b"), slide("new-1"));
  const typed = edit(added, 2, { title: "Gõ" });
  const saved = deck(slide("a"), slide("b"), slide("s9", { title: "Gõ" }));
  const ids = savedSlideIds(typed, saved);
  assert.deepEqual([...ids], [["new-1", "s9"]]);
  const back = undo(remapSlideIds(record(START, added, typed), ids), saved, free(saved));
  assert.deepEqual(back.deck.slides.map((s) => s.slide_id), ["a", "b", "s9"]);
  assert.equal(back.deck.slides[2].title, "Tên new-1");
});

test("dòng trống đã tự biến mất không chiếm một lần hoàn tác, dòng trống đang có thì hoàn tác được", () => {
  const typed = edit(START, 0, { title: "Mới" });
  const blank = edit(typed, 0, { bullets: ["Một", "Hai", ""] });
  assert.deepEqual(undo(record(START, typed, blank), blank, free()).deck.slides[0].bullets, ["Một", "Hai"]);
  const back = undo(record(START, typed, blank, typed), typed, free());
  assert.equal(back.deck.slides[0].title, "Tên a");
});
