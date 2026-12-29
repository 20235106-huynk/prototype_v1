// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { answerRevealed, elementMotion } from "./element-motion.ts";

const FPS = 30;
const at = (frame, duration = 300) => elementMotion(frame, duration, FPS);
const steps = (motion, total) => Array.from({ length: total }, (_, i) => motion.getStepProgress(i, total));

test("bước đầu có ngay, các bước sau lần lượt hiện rồi giữ nguyên", () => {
  assert.deepEqual(steps(at(0), 4), [1, 0, 0, 0]);
  assert.deepEqual(steps(at(299), 4), [1, 1, 1, 1]);
  let before = [0, 0, 0, 0];
  for (let frame = 0; frame < 300; frame += 1) {
    const now = steps(at(frame), 4);
    now.forEach((value, i) => {
      assert.ok(value >= before[i] && value >= 0 && value <= 1, `khung ${frame}, bước ${i}`);
      if (i > 0) assert.ok(value <= now[i - 1], "bước sau không hiện trước bước trước");
    });
    before = now;
  }
});

test("các bước rải đều trong 80% đầu của slide", () => {
  const starts = [1, 2, 3].map((i) => {
    for (let frame = 0; frame < 300; frame += 1) if (at(frame).getStepProgress(i, 4) > 0) return frame;
    return null;
  });
  starts.forEach((frame, k) => assert.ok(Math.abs(frame - 60 * (k + 1)) <= 1, String(starts)));
});

test("slide ngắn hai giây với mười bước vẫn hiện đủ trước khi hết", () => {
  assert.deepEqual(steps(at(59, 60), 10), Array(10).fill(1));
});

test("khối một bước hoặc slide không có thời lượng thì hiện ngay", () => {
  assert.equal(at(0).getStepProgress(0, 1), 1);
  assert.deepEqual(steps(at(0, 0), 3), [1, 1, 1]);
  assert.equal(at(0, 0).progressRatio, 1);
});

test("đáp án hiện ở 30% cuối; trên web không có tiến độ thì hiện ngay", () => {
  assert.equal(answerRevealed(at(0)), false);
  assert.equal(answerRevealed(at(209)), false);
  assert.equal(answerRevealed(at(210)), true);
  assert.equal(answerRevealed(at(299)), true);
  assert.equal(answerRevealed(undefined), true);
  assert.equal(answerRevealed({ headerOpacity: 1 }), true);
});
