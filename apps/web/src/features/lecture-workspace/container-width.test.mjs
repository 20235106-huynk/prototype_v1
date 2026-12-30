// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { containerWidthClass } from "./screens.ts";

test("trang soạn slide và video dùng khung rộng tối đa 1440px, kể cả khi có dấu / cuối", () => {
  assert.equal(containerWidthClass("/lectures/lec-1/slides"), "max-w-[1440px]");
  assert.equal(containerWidthClass("/lectures/lec-1/narration"), "max-w-[1440px]");
  assert.equal(containerWidthClass("/lectures/lec-1/video"), "max-w-[1440px]");
  assert.equal(containerWidthClass("/lectures/lec-1/slides/"), "max-w-[1440px]");
  assert.equal(containerWidthClass("/lectures/lec-1/video/"), "max-w-[1440px]");
  assert.equal(
    containerWidthClass("/lectures/550e8400-e29b-41d4-a716-446655440000/slides"),
    "max-w-[1440px]",
  );
  assert.equal(containerWidthClass("/lectures/lec-1/slides?tab=1#top"), "max-w-[1440px]");
});

test("trang tài liệu và mọi trang khác giữ khung max-w-6xl", () => {
  assert.equal(containerWidthClass("/lectures/lec-1/materials"), "max-w-6xl");
  assert.equal(containerWidthClass("/lectures/lec-1/materials/"), "max-w-6xl");
  assert.equal(containerWidthClass("/"), "max-w-6xl");
  assert.equal(containerWidthClass("/lectures/new"), "max-w-6xl");
  assert.equal(containerWidthClass("/lectures/new/"), "max-w-6xl");
  assert.equal(containerWidthClass("/curricula"), "max-w-6xl");
  assert.equal(containerWidthClass("/curricula/"), "max-w-6xl");
});

test("đường dẫn thừa đoạn con hoặc rỗng vẫn giữ khung max-w-6xl", () => {
  assert.equal(containerWidthClass("/lectures/lec-1"), "max-w-6xl");
  assert.equal(containerWidthClass("/lectures/lec-1/slides/extra"), "max-w-6xl");
  assert.equal(containerWidthClass("/lectures/lec-1/video/extra"), "max-w-6xl");
  assert.equal(containerWidthClass(""), "max-w-6xl");
  assert.equal(containerWidthClass(null), "max-w-6xl");
  assert.equal(containerWidthClass(undefined), "max-w-6xl");
});
