import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const web = new URL("../../apps/web/src/", import.meta.url);
const { defaultStep } = await import(new URL("features/lecture-workspace/default-step.ts", web));

const run = { id: "r1", kind: "outline" };
const lecture = (over = {}) => ({ status: "draft", active_run: null, last_failed_run: null, ...over });

test("bài nháp mở ở Chuẩn bị", () => {
  assert.equal(defaultStep(lecture(), false), "prepare");
});
test("vừa chọn tự viết dàn ý thì mở ở Dàn ý", () => {
  assert.equal(defaultStep(lecture(), true), "outline");
});
test("AI đang làm thì mở ở Dàn ý", () => {
  assert.equal(defaultStep(lecture({ active_run: run }), false), "outline");
});
test("lần chạy vừa lỗi thì mở ở Dàn ý", () => {
  assert.equal(defaultStep(lecture({ last_failed_run: run }), false), "outline");
});
test("đã có dàn ý thì mở ở Dàn ý", () => {
  assert.equal(defaultStep(lecture({ status: "outline_ready" }), false), "outline");
});
test("đã có slide thì mở ở Slide trong mọi trường hợp", () => {
  for (const over of [{}, { active_run: run }, { last_failed_run: run }])
    for (const start of [false, true])
      assert.equal(defaultStep(lecture({ status: "slides_ready", ...over }), start), "slides");
});
test("StepNav không còn giữ bản riêng", () => {
  const nav = readFileSync(new URL("features/lecture-workspace/StepNav.tsx", web), "utf8");
  assert.doesNotMatch(nav, /function defaultStep|type Step =/);
});
test("nút Tự viết dàn ý mở thẳng bước Dàn ý", () => {
  const page = readFileSync(new URL("features/create-lecture/NewLecture.tsx", web), "utf8");
  assert.match(page, /step=outline/);
});
