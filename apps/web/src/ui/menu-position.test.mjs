// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
// Test nghiệm thu, người viết code không sửa file này.
import assert from "node:assert/strict";
import test from "node:test";
import { placeMenu } from "./menu-position.ts";

const view = { width: 1000, height: 800 };
const at = (left, right, top, bottom) => ({ left, right, top, bottom });
const place = (trigger, menu, align = "left", viewport = view) =>
  placeMenu({ trigger, menu, viewport, align });

test("đủ chỗ thì mở xuống dưới, cách nút 4px, cách mép màn hình 8px", () => {
  const box = { width: 256, height: 300 };
  assert.deepEqual(place(at(100, 200, 50, 80), box), { left: 100, top: 84, maxHeight: 708 });
  assert.equal(place(at(500, 600, 50, 80), box, "right").left, 344);
});

test("sát mép trái hoặc phải thì kéo vào trong màn hình", () => {
  const box = { width: 256, height: 300 };
  assert.equal(place(at(100, 200, 50, 80), box, "right").left, 8);
  assert.equal(place(at(900, 980, 50, 80), box).left, 736);
});

test("sát đáy thì mở lên trên, cao quá thì thu lại cho vừa", () => {
  const trigger = at(100, 200, 700, 730);
  assert.deepEqual(place(trigger, { width: 256, height: 300 }), { left: 100, top: 396, maxHeight: 688 });
  assert.deepEqual(place(trigger, { width: 256, height: 900 }), { left: 100, top: 8, maxHeight: 688 });
});

test("cả hai phía đều thiếu chỗ thì mở về phía rộng hơn", () => {
  const box = { width: 256, height: 400 };
  const low = { width: 1000, height: 300 };
  assert.deepEqual(place(at(100, 200, 100, 130), box, "left", low), { left: 100, top: 134, maxHeight: 158 });
});
