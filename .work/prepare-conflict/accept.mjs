import assert from "node:assert/strict";
import { test } from "node:test";
import { isConflicted, sameSnapshot, versionToSend } from "../../apps/web/src/features/lecture-workspace/lesson-draft.ts";

const lesson = (extra = {}) => ({
  title: "Định luật 2 Newton", gradeLevel: "Lớp 10", durationMinutes: 45, minutesTyped: false,
  objectives: "Nêu được định luật", subjectPack: "stem_math_physics", includeImages: true, language: "vi",
  renderOptions: { slide: { theme_name: "academic_dark", show_citations: true }, video: { voice: "vi-female-1" } },
  curriculumItemId: null, curriculumId: null, ...extra,
});
const snap = (extra = {}, source = {}) => ({ lesson: lesson(extra), materialId: "m1", pageStart: 1, pageEnd: 10, ...source });
const draft = (values = {}) => ({ lectureId: "l1", values: lesson({ title: "Đang gõ", ...values }), base: snap(), baseVersion: 4 });

test("không có bản đang sửa thì gửi số mới nhất", () => {
  assert.equal(versionToSend(null, snap(), 9), 9);
  assert.equal(isConflicted(null, snap(), 9), false);
});
test("chỉ phần khác của bài đổi thì vẫn lưu được", () => {
  assert.equal(versionToSend(draft(), snap(), 7), 7);
  assert.equal(isConflicted(draft(), snap(), 7), false);
});
test("nơi khác đổi thông tin tiết dạy thì xung đột", () => {
  assert.equal(versionToSend(draft(), snap({ title: "Tab khác" }), 5), 4);
  assert.equal(isConflicted(draft(), snap({ title: "Tab khác" }), 5), true);
});
for (const source of [{ materialId: "m2" }, { materialId: null }, { pageStart: 3 }, { pageEnd: 12 }, { pageEnd: null }])
  test("nơi khác đổi nguồn thì xung đột: " + JSON.stringify(source), () => assert.equal(isConflicted(draft(), snap({}, source), 5), true));
test("nơi khác lưu đúng chữ mình đang gõ vẫn là đổi so với bản gốc", () =>
  assert.equal(versionToSend(draft(), snap({ title: "Đang gõ" }), 5), 4));
test("thứ tự khóa không tính là đổi, kể cả ở trong", () => {
  const swapped = { video: { voice: "vi-female-1" }, slide: { show_citations: true, theme_name: "academic_dark" } };
  assert.equal(sameSnapshot(snap(), snap({ renderOptions: swapped })), true);
  assert.equal(isConflicted(draft(), snap({ renderOptions: swapped }), 6), false);
});
test("giá trị ở trong đổi thì tính là đổi", () =>
  assert.equal(sameSnapshot(snap(), snap({ renderOptions: { slide: { theme_name: "x", show_citations: true }, video: { voice: "vi-female-1" } } })), false));
test("thứ tự trong mảng có tính", () =>
  assert.equal(sameSnapshot(snap({ renderOptions: [1, 2] }), snap({ renderOptions: [2, 1] })), false));
test("so sánh không sửa dữ liệu vào", () => {
  const a = Object.freeze(snap()); const before = JSON.stringify(a);
  sameSnapshot(a, snap()); assert.equal(JSON.stringify(a), before);
});
