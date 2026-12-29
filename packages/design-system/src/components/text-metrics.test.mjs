import assert from "node:assert/strict";
import test from "node:test";
import { rowWidth } from "./text-metrics.ts";

test("bỏ qua tên khối LaTeX khi đo bề ngang", () => {
  assert.equal(rowWidth("\\begin{pmatrix} a & b \\end{pmatrix}"), rowWidth("ab"));
});

test("công thức dài bất thường không làm treo trang", () => {
  const start = performance.now();
  rowWidth("\\end{{".repeat(40_000));
  // Trước đây mất hơn 2 giây vì thời gian tăng theo bình phương độ dài.
  assert.ok(performance.now() - start < 1000);
});
