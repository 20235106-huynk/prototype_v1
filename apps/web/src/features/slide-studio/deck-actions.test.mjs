// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { addSlide, duplicateSlide, isNewSlide, moveSlide, removeSlide } from "./deck-actions.ts";
import * as deckActions from "./deck-actions.ts";
import { toSaveDeckPayload } from "./save-payload.ts";

const slide = (id, number, fields = {}) => ({
  slide_id: id,
  slide_number: number,
  layout: "bullets",
  title: "Tên " + id,
  bullets: ["Ý một"],
  left_column: [],
  right_column: [],
  speaker_notes: "Ghi chú " + id,
  narration_script: "",
  grounding_status: "grounded",
  grounding_issues: [],
  teacher_edited: false,
  teacher_reviewed: false,
  narration_edited: false,
  source_section_ids: ["sec_01"],
  source_citations: ["Trang 1"],
  ...fields,
});
const deck = () => ({
  deck_title: "Bộ",
  theme: { name: "academic_dark" },
  slides: [slide("s1", 1), slide("s2", 2), slide("s3", 3)],
});
const ids = (result) => result.deck.slides.map((s) => s.slide_id);
const numbers = (result) => result.deck.slides.map((s) => s.slide_number);

test("thêm slide ngay sau slide đang chọn", () => {
  const result = addSlide(deck(), 0);
  const added = result.deck.slides[1];

  assert.equal(result.index, 1);
  assert.deepEqual(numbers(result), [1, 2, 3, 4]);
  assert.deepEqual([ids(result)[0], ...ids(result).slice(2)], ["s1", "s2", "s3"]);
  assert.equal(isNewSlide(added.slide_id), true);
  assert.equal(isNewSlide("s1"), false);
  assert.equal(added.title, "Slide mới");
  assert.equal(added.layout, "bullets");
  assert.equal(added.grounding_status, "manual");
  assert.equal(added.teacher_reviewed, false);
});

test("mỗi slide mới có một mã riêng", () => {
  const once = addSlide(deck(), 0).deck;
  const twice = addSlide(once, 0).deck;
  assert.equal(new Set(twice.slides.map((s) => s.slide_id)).size, 5);
});

test("nhân bản giữ chữ, bỏ hình, âm thanh, nguồn và bản cũ", () => {
  const source = deck();
  source.slides[1] = slide("s2", 2, {
    formula_latex: "x^2",
    image_hint: "Lá cây",
    image_key: "a.png",
    image_url: "https://x/a.png",
    image_source: "drawn",
    figure: { kind: "graph" },
    audio_key: "a.mp3",
    audio_url: "https://x/a.mp3",
    previous_slide: { title: "Cũ" },
  });

  const result = duplicateSlide(source, 1);
  const copy = result.deck.slides[2];

  assert.equal(result.index, 2);
  assert.deepEqual(numbers(result), [1, 2, 3, 4]);
  assert.equal(isNewSlide(copy.slide_id), true);
  assert.deepEqual(
    [copy.title, copy.bullets, copy.formula_latex, copy.speaker_notes, copy.image_hint],
    ["Tên s2", ["Ý một"], "x^2", "Ghi chú s2", "Lá cây"]
  );
  for (const key of ["image_key", "image_url", "image_source", "figure", "audio_key", "audio_url", "previous_slide"]) {
    assert.equal(copy[key] ?? null, null, key);
  }
  assert.deepEqual([copy.source_section_ids, copy.source_citations], [[], []]);
  assert.equal(copy.grounding_status, "manual");
  // Sửa bản sao không được đổi bản gốc.
  assert.notEqual(copy.bullets, result.deck.slides[1].bullets);
});

test("đổi chỗ thì slide đang chọn đi theo, ở hai đầu thì giữ nguyên", () => {
  const right = moveSlide(deck(), 0, 1);
  assert.deepEqual([ids(right), right.index, numbers(right)], [["s2", "s1", "s3"], 1, [1, 2, 3]]);
  const left = moveSlide(deck(), 2, -1);
  assert.deepEqual([ids(left), left.index], [["s1", "s3", "s2"], 1]);
  assert.deepEqual([ids(moveSlide(deck(), 0, -1)), moveSlide(deck(), 0, -1).index], [["s1", "s2", "s3"], 0]);
  assert.deepEqual([ids(moveSlide(deck(), 2, 1)), moveSlide(deck(), 2, 1).index], [["s1", "s2", "s3"], 2]);
});

test("xóa slide, không xóa slide cuối cùng còn lại", () => {
  const middle = removeSlide(deck(), 1);
  assert.deepEqual([ids(middle), middle.index, numbers(middle)], [["s1", "s3"], 1, [1, 2]]);
  assert.equal(removeSlide(deck(), 2).index, 1);
  const only = { ...deck(), slides: [slide("s1", 1)] };
  assert.deepEqual([ids(removeSlide(only, 0)), removeSlide(only, 0).index], [["s1"], 0]);
});

test("không sửa thẳng tham số", () => {
  const source = deck();
  const before = JSON.stringify(source);
  addSlide(source, 0);
  duplicateSlide(source, 0);
  moveSlide(source, 0, 1);
  removeSlide(source, 0);
  assert.equal(JSON.stringify(source), before);
});

test("lúc lưu, slide mới gửi mã trống để máy chủ cấp", () => {
  const payload = toSaveDeckPayload(addSlide(deck(), 0).deck, 4);
  assert.deepEqual(
    payload.slides.map((s) => s.slide_id),
    ["s1", null, "s2", "s3"]
  );
});

test("moveSlideTo kéo slide tới vị trí bất kỳ (tiến và lùi) và đánh lại số trang", () => {
  const four = {
    ...deck(),
    slides: [slide("s1", 1), slide("s2", 2), slide("s3", 3), slide("s4", 4)],
  };

  const forward = deckActions.moveSlideTo(four, 0, 2);
  assert.deepEqual(ids(forward), ["s2", "s3", "s1", "s4"]);
  assert.deepEqual(numbers(forward), [1, 2, 3, 4]);
  assert.equal(forward.index, 2);

  const backward = deckActions.moveSlideTo(four, 3, 1);
  assert.deepEqual(ids(backward), ["s1", "s4", "s2", "s3"]);
  assert.deepEqual(numbers(backward), [1, 2, 3, 4]);
  assert.equal(backward.index, 1);

  const toStart = deckActions.moveSlideTo(four, 3, 0);
  assert.deepEqual(ids(toStart), ["s4", "s1", "s2", "s3"]);
  assert.equal(toStart.index, 0);

  const toEnd = deckActions.moveSlideTo(four, 0, 3);
  assert.deepEqual(ids(toEnd), ["s2", "s3", "s4", "s1"]);
  assert.equal(toEnd.index, 3);
});

test("moveSlideTo giữ nguyên khi cùng vị trí, ngoài phạm vi hoặc bộ 1 slide", () => {
  const source = deck();
  const same = deckActions.moveSlideTo(source, 1, 1);
  assert.deepEqual(ids(same), ["s1", "s2", "s3"]);
  assert.equal(same.index, 1);

  for (const [from, to] of [
    [-1, 1],
    [3, 1],
    [1, -1],
    [1, 3],
    [0.5, 2],
    [0, Number.NaN],
  ]) {
    const res = deckActions.moveSlideTo(source, from, to);
    assert.deepEqual(ids(res), ["s1", "s2", "s3"], `${from}->${to}`);
    assert.equal(res.index, from, `${from}->${to}`);
  }

  const only = { ...deck(), slides: [slide("s1", 1)] };
  const stay = deckActions.moveSlideTo(only, 0, 0);
  assert.deepEqual(ids(stay), ["s1"]);
  assert.equal(stay.index, 0);
});

test("moveSlideTo không sửa tham số và giữ nguyên trường cũ của slide", () => {
  const source = {
    ...deck(),
    slides: [
      slide("s1", 1, { figure: { kind: "graph" }, previous_slide: { title: "Bản cũ" } }),
      slide("s2", 2, { elements: [{ type: "key_takeaways", items: ["Ý"] }] }),
      slide("s3", 3),
    ],
  };
  const before = JSON.stringify(source);

  const moved = deckActions.moveSlideTo(source, 0, 2);
  assert.equal(JSON.stringify(source), before);
  assert.deepEqual(moved.deck.slides[2].figure, { kind: "graph" });
  assert.deepEqual(moved.deck.slides[2].previous_slide, { title: "Bản cũ" });
  assert.deepEqual(moved.deck.slides[0].elements, [{ type: "key_takeaways", items: ["Ý"] }]);
});
