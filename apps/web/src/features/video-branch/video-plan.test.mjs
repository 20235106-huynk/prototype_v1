// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { pendingNarration, revoicedSlides, videoIsCurrent } from "./video-plan.ts";

const slide = (number, fields = {}) => ({
  slide_id: "s" + number,
  slide_number: number,
  title: "Tên " + number,
  narration_script: "Lời " + number,
  narration_edited: false,
  ...fields,
});

test("lời cũ từng sửa tay thì chờ giáo viên, lời cũ của AI thì AI viết lại", () => {
  const slides = [slide(1), slide(2, { narration_edited: true }), slide(3), slide(4, { narration_edited: true })];

  assert.deepEqual(pendingNarration(slides, ["s2", "s3"], []), {
    waiting: ["s2"],
    aiWillWrite: ["s3"],
  });
});

test("slide chưa có lời đọc thì AI viết, kể cả khi chỉ có khoảng trắng", () => {
  const slides = [slide(1, { narration_script: "" }), slide(2, { narration_script: "  \n" }), slide(3)];

  assert.deepEqual(pendingNarration(slides, [], []), { waiting: [], aiWillWrite: ["s1", "s2"] });
});

test("slide đang sửa dở mà còn chữ thì AI không viết", () => {
  const slides = [slide(1), slide(2, { narration_script: "" }), slide(3, { narration_edited: true })];
  const result = pendingNarration(slides, ["s1", "s3"], ["s1", "s2", "s3"]);

  assert.deepEqual(result.aiWillWrite, ["s2"]);
  // Chưa lưu thì máy chủ vẫn coi là cũ.
  assert.deepEqual(result.waiting, ["s3"]);
});

test("liệt kê slide phải đọc lại theo thứ tự trong bài, bỏ mã lạ", () => {
  const slides = [slide(1), slide(2), slide(3), slide(4)];
  const plan = { rewrite_slide_ids: [], revoice_slide_ids: ["s4", "da-xoa", "s2"], cost: 4 };

  assert.deepEqual(revoicedSlides(slides, plan), [
    { slide_number: 2, title: "Tên 2" },
    { slide_number: 4, title: "Tên 4" },
  ]);
  assert.deepEqual(revoicedSlides(slides, null), []);
});

const video = {
  voice: "vi-female-1",
  speech_rate: 1,
  resolution: "1080p",
  animation_style: "smooth",
  include_subtitles: true,
};
const current = (fields = {}) =>
  videoIsCurrent({
    hasVideo: true,
    outdated: false,
    hasUnsavedNarration: false,
    options: { ...video },
    builtOptions: video,
    ...fields,
  });

test("video đang mới khi không có gì khác lần dựng trước", () => {
  assert.equal(current(), true);
  // Thứ tự khóa khác nhau không phải là thay đổi.
  assert.equal(current({ options: Object.fromEntries(Object.entries(video).reverse()) }), true);
});

test("đổi bất cứ thứ gì thì được cập nhật video", () => {
  assert.equal(current({ hasVideo: false }), false);
  assert.equal(current({ outdated: true }), false);
  assert.equal(current({ hasUnsavedNarration: true }), false);
  for (const change of [
    { voice: "vi-male-1" },
    { speech_rate: 1.05 },
    { resolution: "720p" },
    { animation_style: "none" },
    { include_subtitles: false },
  ]) {
    assert.equal(current({ options: { ...video, ...change } }), false, JSON.stringify(change));
  }
});
