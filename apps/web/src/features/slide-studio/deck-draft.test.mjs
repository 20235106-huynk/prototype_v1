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

const ids = (draft) => draft.local.slides.map((s) => s.slide_id);

test("thêm, xóa hay đổi thứ tự slide là chưa lưu", () => {
  const draft = startDraft(two());
  assert.equal(isDirty(edit(draft, deck([slide("s2"), slide("s1")]))), true);
  assert.equal(isDirty(edit(draft, deck([slide("s1")]))), true);
  assert.equal(isDirty(edit(draft, deck([slide("s1"), slide("new-1"), slide("s2")]))), true);
});

test("lưu xong thì slide mới nhận mã của máy chủ theo vị trí đã gửi", () => {
  const sent = deck([slide("s1"), slide("new-1", { title: "Slide mới" }), slide("s2")]);
  const server = deck([slide("s1"), slide("a9", { title: "Slide mới" }), slide("s2")]);

  const saved = afterSave(edit(startDraft(two()), sent), sent, server);
  assert.deepEqual(ids(saved), ["s1", "a9", "s2"]);
  assert.equal(isDirty(saved), false);

  const typing = deck([slide("s1"), slide("new-1", { title: "Gõ thêm" }), slide("s2")]);
  const later = afterSave(edit(startDraft(two()), typing), sent, server);
  assert.equal(at(later, "a9").title, "Gõ thêm");
  assert.equal(isDirty(later), true);
});

test("thao tác làm trong lúc chờ lưu vẫn còn", () => {
  const sent = deck([slide("s1"), slide("new-1"), slide("s2")]);
  const server = deck([slide("s1"), slide("a9", { title: "Tên new-1" }), slide("s2")]);
  const after = (slides) => afterSave(edit(startDraft(two()), deck(slides)), sent, server);

  const moved = after([slide("s2"), slide("new-1"), slide("s1"), slide("new-2")]);
  assert.deepEqual(ids(moved), ["s2", "a9", "s1", "new-2"]);
  assert.equal(isDirty(moved), true);

  // Xóa slide mới lúc nó đang được lưu: không được hiện lại.
  const removed = after([slide("s1"), slide("s2")]);
  assert.deepEqual(ids(removed), ["s1", "s2"]);
  assert.equal(isDirty(removed), true);
});

test("nơi khác sửa chữ thì thứ tự và slide mới của mình vẫn còn", () => {
  const draft = edit(startDraft(two()), deck([slide("s2"), slide("new-1"), slide("s1")]));

  const merged = receive(draft, two({ callout: "Nơi khác" }));

  assert.deepEqual(ids(merged), ["s2", "new-1", "s1"]);
  assert.equal(at(merged, "s1").callout, "Nơi khác");
  assert.deepEqual(merged.conflicts, none);
  assert.deepEqual(
    merged.local.slides.map((s) => s.slide_number),
    [1, 2, 3]
  );
});

test("hai nơi cùng đổi danh sách thì giữ thứ tự của mình và thêm slide của nơi kia", () => {
  const draft = edit(startDraft(two()), deck([slide("s2"), slide("new-1"), slide("s1")]));
  const merged = receive(draft, deck([slide("s1"), slide("s3"), slide("s2")]));
  assert.deepEqual(ids(merged), ["s2", "new-1", "s1", "s3"]);
});

test("mình xóa slide: nơi kia không sửa thì xóa, vừa sửa thì giữ", () => {
  const draft = edit(startDraft(two()), deck([slide("s1")]));
  assert.deepEqual(ids(receive(draft, two({ callout: "Khác" }))), ["s1"]);

  const kept = receive(draft, two({}, { title: "Vừa sửa ở nơi khác" }));
  assert.deepEqual(ids(kept), ["s1", "s2"]);
  assert.equal(at(kept, "s2").title, "Vừa sửa ở nơi khác");
});

test("nơi kia xóa slide mình đang sửa thì chữ còn lại trong một slide mới", () => {
  const draft = edit(startDraft(two()), two({}, { title: "Đang sửa" }));

  const merged = receive(draft, deck([slide("s1")]));

  assert.equal(merged.local.slides.length, 2);
  assert.match(ids(merged)[1], /^new-/);
  assert.equal(merged.local.slides[1].title, "Đang sửa");
  assert.equal(isDirty(merged), true);

  // Không sửa gì ở slide đó thì theo bên xóa, dù mình có đổi danh sách.
  const reordered = edit(startDraft(two()), deck([slide("s2"), slide("new-1"), slide("s1")]));
  assert.deepEqual(ids(receive(reordered, deck([slide("s1")]))), ["new-1", "s1"]);
});

test("mất câu trả lời của lần lưu thì không tạo slide trùng", () => {
  const blank = (id) => ({ slide_id: id, title: "Slide mới", bullets: [] });
  // Máy chủ điền đủ các ô trống.
  const stored = (id) => slide(id, { title: "Slide mới", bullets: [], subtitle: null, elements: [] });
  const draft = edit(startDraft(two()), deck([slide("s1"), blank("new-1"), blank("new-2"), slide("s2")]));

  const both = receive(draft, deck([slide("s1"), stored("a8"), stored("a9"), slide("s2")]));
  assert.deepEqual(ids(both), ["s1", "a8", "a9", "s2"]);
  assert.equal(isDirty(both), false);

  const one = receive(draft, deck([slide("s1"), stored("a8"), slide("s2")]));
  assert.deepEqual(ids(one), ["s1", "a8", "new-2", "s2"]);
});
