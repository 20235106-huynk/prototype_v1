// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { playedShare, sceneIndexAt, scenesFromChapters, timeForKey } from "./player-time.ts";

const CHAPTERS = [
  { title: "Mở đầu", start_sec: 0 },
  { title: "Đồ thị", start_sec: 7.5 },
  { title: "Tóm tắt", start_sec: 20 },
];

test("mốc của video thành các đoạn nối tiếp, đoạn cuối kéo tới hết video", () => {
  assert.deepEqual(scenesFromChapters(CHAPTERS, 31), [
    { title: "Mở đầu", start: 0, end: 7.5 },
    { title: "Đồ thị", start: 7.5, end: 20 },
    { title: "Tóm tắt", start: 20, end: 31 },
  ]);
});

test("video cũ không có mốc là một đoạn; chưa biết thời lượng thì chưa có đoạn nào", () => {
  assert.deepEqual(scenesFromChapters([], 10), [{ title: "", start: 0, end: 10 }]);
  assert.deepEqual(scenesFromChapters(CHAPTERS, Number.NaN), []);
  assert.equal(scenesFromChapters(CHAPTERS, 15).length, 2, "bỏ mốc nằm ngoài video");
});

test("tìm cảnh theo giây, đúng ranh giới thì thuộc cảnh sau", () => {
  const scenes = scenesFromChapters(CHAPTERS, 31);
  assert.deepEqual([0, 7.4, 7.5, 20, 31, 99].map((t) => sceneIndexAt(scenes, t)), [0, 0, 1, 2, 2, 2]);
  assert.deepEqual(scenes.map((scene) => playedShare(scene, 13.75)), [1, 0.5, 0]);
});

test("phím tua không vượt ra ngoài video", () => {
  assert.equal(timeForKey("ArrowRight", false, 10, 31), 15);
  assert.equal(timeForKey("ArrowLeft", true, 10, 31), 9);
  assert.equal(timeForKey("ArrowLeft", false, 2, 31), 0);
  assert.equal(timeForKey("End", false, 2, 31), 31);
  assert.equal(timeForKey("a", false, 2, 31), null);
});
