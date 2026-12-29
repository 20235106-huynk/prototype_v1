// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import {
  DEFAULT_FPS,
  DEFAULT_PAUSE_SEC,
  DEFAULT_SCENE_DURATION_SEC,
  MIN_SCENE_DURATION_SEC,
  buildSceneTimeline,
  findSceneAtFrame,
  sceneDurationFrames,
  sceneDurationSec,
  totalTimelineFrames,
} from "./timeline.ts";

function slide(slideId, estimatedDurationSec) {
  return {
    slide_id: slideId,
    estimated_duration_sec: estimatedDurationSec,
  };
}

test("hằng số thời lượng khớp với backend và renderer", () => {
  assert.equal(DEFAULT_FPS, 30);
  assert.equal(DEFAULT_PAUSE_SEC, 0.6);
  assert.equal(MIN_SCENE_DURATION_SEC, 2);
  assert.equal(DEFAULT_SCENE_DURATION_SEC, 6);
});

test("sceneDurationSec: xử lý nghỉ null/undefined, 0, 5, sàn 2 giây và làm tròn 2 chữ số", () => {
  // Nghỉ null hoặc bỏ trống dùng mặc định 0.6s.
  assert.equal(sceneDurationSec(3.0, null), 3.6);
  assert.equal(sceneDurationSec(3.0, undefined), 3.6);
  assert.equal(sceneDurationSec(3.0), 3.6);

  // Nghỉ bằng 0 không bị rơi về mặc định 0.6s.
  assert.equal(sceneDurationSec(3.0, 0), 3);
  assert.equal(sceneDurationSec(2.4, 0), 2.4);

  // Nghỉ 5 giây.
  assert.equal(sceneDurationSec(2.5, 5), 7.5);
  assert.equal(sceneDurationSec(0, 5), 5);

  // Sàn tối thiểu 2 giây.
  assert.equal(sceneDurationSec(0, 0), 2);
  assert.equal(sceneDurationSec(1.2, 0), 2);
  assert.equal(sceneDurationSec(1.2, null), 2);
  assert.equal(sceneDurationSec(1.4, null), 2);

  // Làm tròn 2 chữ số thập phân giống voice_all_slides.
  assert.equal(sceneDurationSec(2.344, 0.6), 2.94);
  assert.equal(sceneDurationSec(2.346, 0.6), 2.95);
  assert.equal(sceneDurationSec(1.45, 0.6), 2.05);
});

test("sceneDurationFrames: làm tròn từng cảnh, giữ sàn 2 giây và dùng mặc định 6 giây khi thiếu", () => {
  assert.equal(sceneDurationFrames(slide("s1", 4)), 120);
  assert.equal(sceneDurationFrames(slide("s1", 2.02), 30), 61);
  assert.equal(sceneDurationFrames(slide("s1", 2.016), 30), 60);

  // Tối thiểu 2 giây theo fps.
  assert.equal(sceneDurationFrames(slide("s1", 0.5), 30), 60);
  assert.equal(sceneDurationFrames(slide("s1", 1.9), 25), 50);

  // Thời lượng không dương hoặc không hợp lệ dùng mặc định 6 giây.
  assert.equal(sceneDurationFrames(slide("s1", 0), 30), 180);
  assert.equal(sceneDurationFrames(slide("s1", -2), 30), 180);
  assert.equal(sceneDurationFrames(slide("s1", Number.NaN), 30), 180);
});

test("buildSceneTimeline và totalTimelineFrames: tổng frame luôn bằng tổng các cảnh", () => {
  // Trường hợp làm tròn lên từng cảnh: 3 * round(2.02 * 30) = 183 (không phải round(6.06 * 30) = 182).
  const roundUp = buildSceneTimeline(
    [slide("s1", 2.02), slide("s2", 2.02), slide("s3", 2.02)],
    30
  );
  assert.deepEqual(roundUp, [
    { index: 0, slideId: "s1", from: 0, durationInFrames: 61, endFrame: 61 },
    { index: 1, slideId: "s2", from: 61, durationInFrames: 61, endFrame: 122 },
    { index: 2, slideId: "s3", from: 122, durationInFrames: 61, endFrame: 183 },
  ]);
  assert.equal(totalTimelineFrames(roundUp), 183);

  // Trường hợp làm tròn xuống từng cảnh: 3 * round(2.016 * 30) = 180 (không phải round(6.048 * 30) = 181).
  const roundDown = buildSceneTimeline(
    [slide("s1", 2.016), slide("s2", 2.016), slide("s3", 2.016)],
    30
  );
  assert.equal(totalTimelineFrames(roundDown), 180);

  // Nhiều cảnh có độ dài khác nhau, có cảnh dưới 2 giây.
  const mixed = buildSceneTimeline(
    [slide("a", 2.5), slide("b", 4), slide("c", 1.0)],
    30
  );
  assert.deepEqual(mixed, [
    { index: 0, slideId: "a", from: 0, durationInFrames: 75, endFrame: 75 },
    { index: 1, slideId: "b", from: 75, durationInFrames: 120, endFrame: 195 },
    { index: 2, slideId: "c", from: 195, durationInFrames: 60, endFrame: 255 },
  ]);
  assert.equal(totalTimelineFrames(mixed), 255);
});

test("findSceneAtFrame: đúng tại biên giữa các cảnh và kẹp khi ngoài khoảng", () => {
  const segments = buildSceneTimeline(
    [slide("s1", 2.5), slide("s2", 4), slide("s3", 2)],
    30
  );
  // s1: [0, 75), s2: [75, 195), s3: [195, 255)
  assert.equal(findSceneAtFrame(segments, 0)?.slideId, "s1");
  assert.equal(findSceneAtFrame(segments, 74)?.slideId, "s1");
  assert.equal(findSceneAtFrame(segments, 75)?.slideId, "s2");
  assert.equal(findSceneAtFrame(segments, 194)?.slideId, "s2");
  assert.equal(findSceneAtFrame(segments, 195)?.slideId, "s3");
  assert.equal(findSceneAtFrame(segments, 254)?.slideId, "s3");

  // Ngoài khoảng: kẹp về cảnh đầu và cảnh cuối.
  assert.equal(findSceneAtFrame(segments, -1)?.slideId, "s1");
  assert.equal(findSceneAtFrame(segments, -100)?.slideId, "s1");
  assert.equal(findSceneAtFrame(segments, 255)?.slideId, "s3");
  assert.equal(findSceneAtFrame(segments, 9999)?.slideId, "s3");
});

test("danh sách cảnh rỗng: trả timeline rỗng, tổng 0 frame và tìm cảnh trả null", () => {
  const empty = buildSceneTimeline([], 30);
  assert.deepEqual(empty, []);
  assert.equal(totalTimelineFrames(empty), 0);
  assert.equal(findSceneAtFrame(empty, 0), null);
  assert.equal(findSceneAtFrame(empty, -1), null);
  assert.equal(findSceneAtFrame(empty, 100), null);
});
