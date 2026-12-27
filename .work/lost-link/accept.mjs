import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { registerHooks } from "node:module";
import { test } from "node:test";

// save-lesson.ts gọi "@/lib/api": thay bằng máy chủ giả để chạy được bằng Node trần.
const stub = `
export class ApiError extends Error {
  constructor(message, status, conflict = null) { super(message); this.status = status; this.conflict = conflict; }
}
export const calls = [];
export const server = { reply: () => ({}) };
const send = async (kind, body) => { calls.push({ kind, body }); return server.reply(body); };
export const createLecture = (token, body) => send("create", body);
export const updateLecture = (token, id, body) => send("update", body);
`;
const url = "data:text/javascript," + encodeURIComponent(stub);
registerHooks({
  resolve: (name, context, next) =>
    name.startsWith("@/lib/api") ? { url, shortCircuit: true } : next(name, context),
});
const root = new URL("../../", import.meta.url);
const read = (path) => readFileSync(new URL(path, root), "utf8");
const api = await import(url);
const { saveLesson } = await import(
  new URL("apps/web/src/features/create-lecture/save-lesson.ts", root)
);

const lecture = {
  id: "l1", content_version: 4, material_id: null, curriculum_item_id: null,
  source_page_start: null, source_page_end: null,
};
const payload = { title: "Bài 1", curriculum_item_id: "c1" };
const lost = () =>
  new api.ApiError("Không tìm thấy bài trong chương trình.", 409, {
    code: "curriculum_unavailable", message: "Không tìm thấy bài trong chương trình.",
  });
const failWhenLinked = (error) => {
  api.calls.length = 0;
  api.server.reply = (body) => {
    if (body.curriculum_item_id) throw error;
    return { ...lecture, ...body };
  };
};

for (const [name, current] of [["tạo", null], ["sửa", lecture]]) {
  test(`${name}: bài không gắn được thì lưu lại không kèm bài đó`, async () => {
    failWhenLinked(lost());
    const saved = await saveLesson("t", current, payload);
    assert.equal(saved.lostItemId, "c1");
    assert.equal(api.calls.length, 2);
    assert.equal(api.calls[1].body.curriculum_item_id, null);
    assert.equal(api.calls[1].body.title, "Bài 1");
  });
}
for (const error of [
  new api.ApiError("Không tìm thấy bài giảng.", 404),
  new api.ApiError("Khoảng trang không hợp lệ.", 422),
  new api.ApiError("Bản cũ.", 409, { code: "version_conflict", message: "Bản cũ." }),
  new api.ApiError("Máy chủ lỗi.", 500),
]) {
  test(`lỗi khác (${error.status}) thì báo ra, không gửi lại`, async () => {
    failWhenLinked(error);
    await assert.rejects(saveLesson("t", lecture, payload), error);
    assert.equal(api.calls.length, 1);
  });
}
test("lưu được ngay thì không mất liên kết", async () => {
  api.calls.length = 0;
  api.server.reply = (body) => ({ ...lecture, ...body });
  assert.equal((await saveLesson("t", lecture, payload)).lostItemId, null);
  assert.equal(api.calls.length, 1);
});
test("mã lỗi có ở cả API, kiểu dùng chung và spec", () => {
  for (const path of [
    "apps/api/app/domains/lectures/schemas.py",
    "apps/api/app/domains/lectures/runs.py",
    "apps/api/app/domains/lectures/curriculum_fill.py",
    "packages/design-system/src/types/lecture.ts",
    "spec/06-api-and-realtime-events.md",
  ])
    assert.match(read(path), /curriculum_unavailable/, path);
});
