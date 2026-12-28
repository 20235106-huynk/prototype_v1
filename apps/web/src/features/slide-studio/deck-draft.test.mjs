// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import {
  afterSave,
  discardConflicted,
  isDirty,
  keepMine,
  receive,
  startDraft,
} from "./deck-draft.ts";

const slide = (id, fields = {}) => ({
  slide_id: id,
  title: "Tên " + id,
  bullets: ["Ý một"],
  left_column: [],
  right_column: [],
  callout: null,
  teacher_edited: false,
  image_url: id + "?1",
  ...fields,
});
const deck = (slides, fields = {}) => ({
  deck_title: "Bộ",
  theme: { name: "academic_dark" },
  slides,
  ...fields,
});
const two = (first = {}, second = {}, fields = {}) =>
  deck([slide("s1", first), slide("s2", second)], fields);
/** Giáo viên sửa: chỉ local đổi. */
const edit = (draft, local) => ({ ...draft, local });
const at = (draft, id) => draft.local.slides.find((s) => s.slide_id === id);
const none = { slideIds: [], deck: false };

test("mở bài thì chưa có gì để lưu, sửa thì có", () => {
  const draft = startDraft(two());
  assert.equal(isDirty(draft), false);
  assert.deepEqual(draft.conflicts, none);
  assert.equal(isDirty(edit(draft, two({ title: "Mới" }))), true);
  assert.equal(isDirty(edit(draft, two({}, {}, { theme: { name: "modern_light" } }))), true);
});

test("dòng trống vừa xuống không tính là sửa", () => {
  const draft = startDraft(two());
  assert.equal(isDirty(edit(draft, two({ bullets: ["Ý một", ""] }))), false);
  assert.equal(isDirty(edit(draft, two({ bullets: ["Ý một", "Ý hai"] }))), true);
});

test("lưu xong không lấy mất dòng trống đang gõ", () => {
  const local = two({ bullets: ["Ý một", "Ý hai", ""] });
  const draft = edit(startDraft(two()), local);
  const server = two({ bullets: ["Ý một", "Ý hai"], teacher_edited: true });

  const saved = afterSave(draft, local, server);

  assert.deepEqual(at(saved, "s1").bullets, ["Ý một", "Ý hai", ""]);
  assert.equal(at(saved, "s1").teacher_edited, true);
  assert.equal(isDirty(saved), false);
  assert.deepEqual(saved.conflicts, none);
});

test("chữ gõ thêm trong lúc chờ lưu vẫn còn và vẫn là chưa lưu", () => {
  const sent = two({ title: "Mới" });
  const draft = edit(startDraft(two()), two({ title: "Mới hơn" }));

  const saved = afterSave(draft, sent, two({ title: "Mới" }));

  assert.equal(at(saved, "s1").title, "Mới hơn");
  assert.equal(isDirty(saved), true);
  assert.deepEqual(saved.conflicts, none);
});

test("máy chủ chỉnh lại giá trị vừa gửi thì theo máy chủ, không lưu lặp mãi", () => {
  // Máy chủ cắt khoảng trắng trong các khối thành phần.
  const sent = two({ elements: [{ type: "pitfall_alert", title: "Lưu ý " }] });
  const server = two({ elements: [{ type: "pitfall_alert", title: "Lưu ý" }] });

  const saved = afterSave(edit(startDraft(two()), sent), sent, server);

  assert.deepEqual(at(saved, "s1").elements, at({ local: server }, "s1").elements);
  assert.equal(isDirty(saved), false);
});

test("hai nơi sửa khác ô thì ghép, không hỏi", () => {
  const draft = edit(startDraft(two()), two({ title: "Của tôi" }));

  const merged = receive(draft, two({ callout: "Nơi khác" }, { title: "Nơi khác" }));

  assert.equal(at(merged, "s1").title, "Của tôi");
  assert.equal(at(merged, "s1").callout, "Nơi khác");
  assert.equal(at(merged, "s2").title, "Nơi khác");
  assert.deepEqual(merged.conflicts, none);
  assert.equal(isDirty(merged), true);
});

test("hai nơi sửa cùng một ô thì giữ chữ đang gõ và báo xung đột", () => {
  const draft = edit(startDraft(two()), two({ title: "Của tôi" }));

  const merged = receive(draft, two({ title: "Nơi khác" }));

  assert.equal(at(merged, "s1").title, "Của tôi");
  assert.deepEqual(merged.conflicts, { slideIds: ["s1"], deck: false });
});

test("sửa trùng nhau thì không phải xung đột", () => {
  const draft = edit(startDraft(two()), two({ title: "Giống" }));
  const merged = receive(draft, two({ title: "Giống" }));
  assert.deepEqual(merged.conflicts, none);
  assert.equal(isDirty(merged), false);
});

test("xung đột không tự mất khi có thêm bản mới", () => {
  const draft = edit(startDraft(two()), two({ title: "Của tôi" }));
  const first = receive(draft, two({ title: "Nơi khác" }));

  const second = receive(first, two({ title: "Nơi khác" }, { callout: "Thêm" }));

  assert.deepEqual(second.conflicts.slideIds, ["s1"]);
  assert.equal(at(second, "s1").title, "Của tôi");
  assert.equal(at(second, "s2").callout, "Thêm");
  // Nơi kia sửa lại đúng như của mình thì hết xung đột.
  assert.deepEqual(receive(second, two({ title: "Của tôi" })).conflicts, none);
});

test("giữ bản đang sửa thì còn chữ của mình để lưu", () => {
  const draft = edit(startDraft(two()), two({ title: "Của tôi" }));
  const kept = keepMine(receive(draft, two({ title: "Nơi khác" })));
  assert.deepEqual(kept.conflicts, none);
  assert.equal(at(kept, "s1").title, "Của tôi");
  assert.equal(isDirty(kept), true);
});

test("bỏ bản đang sửa chỉ bỏ slide bị xung đột", () => {
  const draft = edit(startDraft(two()), two({ title: "Của tôi" }, { title: "Cũng của tôi" }));
  const dropped = discardConflicted(receive(draft, two({ title: "Nơi khác" })));
  assert.deepEqual(dropped.conflicts, none);
  assert.equal(at(dropped, "s1").title, "Nơi khác");
  assert.equal(at(dropped, "s2").title, "Cũng của tôi");
  assert.equal(isDirty(dropped), true);
});

test("màu slide bị đổi ở hai nơi cũng phải hỏi", () => {
  const mine = two({}, {}, { theme: { name: "modern_light" } });
  const theirs = two({}, {}, { theme: { name: "minimal_slate" } });

  const merged = receive(edit(startDraft(two()), mine), theirs);

  assert.deepEqual(merged.conflicts, { slideIds: [], deck: true });
  assert.equal(merged.local.theme.name, "modern_light");
  assert.equal(discardConflicted(merged).local.theme.name, "minimal_slate");
  assert.equal(keepMine(merged).local.theme.name, "modern_light");
});

test("URL hình mới không làm nút lưu sáng lên hay thành xung đột", () => {
  const draft = edit(startDraft(two()), two({ title: "Của tôi" }));
  const merged = receive(draft, two({ image_url: "s1?2" }, { image_url: "s2?2" }));
  assert.equal(at(merged, "s1").image_url, "s1?2");
  assert.deepEqual(merged.conflicts, none);
  assert.equal(isDirty(receive(startDraft(two()), two({ image_url: "s1?2" }))), false);
});

test("danh sách và thứ tự slide theo máy chủ", () => {
  const draft = edit(startDraft(two()), two({ title: "Của tôi" }));
  const merged = receive(draft, deck([slide("s3"), slide("s1")]));
  assert.deepEqual(
    merged.local.slides.map((s) => s.slide_id),
    ["s3", "s1"]
  );
  assert.equal(at(merged, "s1").title, "Của tôi");
});

test("không sửa thẳng tham số", () => {
  const draft = edit(startDraft(two()), two({ title: "Của tôi" }));
  const before = JSON.stringify(draft);
  const merged = receive(draft, two({ title: "Nơi khác" }));
  const snapshot = JSON.stringify(merged);
  afterSave(draft, draft.local, two({ title: "Của tôi" }));
  keepMine(merged);
  discardConflicted(merged);
  assert.equal(JSON.stringify(draft), before);
  assert.equal(JSON.stringify(merged), snapshot);
});
