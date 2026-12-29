// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { remapFrameForTimeline } from "./preview-frame.ts";

const seg = (index, slideId, from, durationInFrames) => ({
  index,
  slideId,
  from,
  durationInFrames,
  endFrame: from + durationInFrames,
});

test("giữ đúng cảnh và vị trí tương đối khi cảnh đứng trước dài ra", () => {
  const prevSegments = [seg(0, "s1", 0, 90), seg(1, "s2", 90, 90)];
  const nextSegments = [seg(0, "s1", 0, 150), seg(1, "s2", 150, 90)];

  const nextFrame = remapFrameForTimeline({
    prevSegments,
    nextSegments,
    currentFrame: 110,
    activeSlideId: "s2",
  });
  assert.equal(nextFrame, 170);
});

test("giữ đúng cảnh và vị trí tương đối khi cảnh đứng trước bị ẩn", () => {
  const prevSegments = [seg(0, "s1", 0, 90), seg(1, "s2", 90, 120)];
  const nextSegments = [seg(0, "s2", 0, 120)];

  const nextFrame = remapFrameForTimeline({
    prevSegments,
    nextSegments,
    currentFrame: 125,
    activeSlideId: "s2",
  });
  assert.equal(nextFrame, 35);
});

test("kẹp vào frame cuối của cảnh khi cảnh đang chọn ngắn hơn vị trí cũ", () => {
  const prevSegments = [seg(0, "s1", 0, 90), seg(1, "s2", 90, 150)];
  const nextSegments = [seg(0, "s1", 0, 90), seg(1, "s2", 90, 60)];

  const nextFrame = remapFrameForTimeline({
    prevSegments,
    nextSegments,
    currentFrame: 210,
    activeSlideId: "s2",
  });
  assert.equal(nextFrame, 149);
});

test("kẹp vào trục thời gian mới khi cảnh đang chọn bị ẩn hoặc xóa", () => {
  const prevSegments = [seg(0, "s1", 0, 90), seg(1, "s2", 90, 90)];
  const nextSegments = [seg(0, "s1", 0, 90)];

  const clampedEnd = remapFrameForTimeline({
    prevSegments,
    nextSegments,
    currentFrame: 130,
    activeSlideId: "s2",
  });
  assert.equal(clampedEnd, 89);

  const keptInRange = remapFrameForTimeline({
    prevSegments,
    nextSegments,
    currentFrame: 45,
    activeSlideId: "s2",
  });
  assert.equal(keptInRange, 45);
});

test("trả về 0 khi trục thời gian rỗng", () => {
  const prevSegments = [seg(0, "s1", 0, 90)];
  const nextFrame = remapFrameForTimeline({
    prevSegments,
    nextSegments: [],
    currentFrame: 40,
    activeSlideId: "s1",
  });
  assert.equal(nextFrame, 0);
});
