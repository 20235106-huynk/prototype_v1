import assert from "node:assert/strict";
import test from "node:test";
import { formulaHeight, rowWidth } from "./text-metrics.ts";

test("bỏ qua tên khối LaTeX khi đo bề ngang", () => {
  assert.equal(rowWidth("\\begin{pmatrix} a & b \\end{pmatrix}"), rowWidth("ab"));
});

test("công thức dài bất thường không làm treo trang", () => {
  const start = performance.now();
  rowWidth("\\end{{".repeat(40_000));
  formulaHeight("\\begin{{|}}a".repeat(40_000), 30);
  formulaHeight("\\begin{a}".repeat(40_000), 30);
  // Trước đây mất hơn 2 giây vì thời gian tăng theo bình phương độ dài.
  assert.ok(performance.now() - start < 1000);
});

test("ma trận đứng cạnh nhau: khối cao nhất quyết định chiều cao", () => {
  const block = (rows, name = "pmatrix") =>
    `\\begin{${name}}${Array(rows).fill("a & b").join(" \\\\ ")}\\end{${name}}`;
  const height = (latex) => formulaHeight(latex, 30);
  assert.equal(height(`${block(3)} + ${block(2)}`), height(block(3)));
  assert.ok(height(block(3)) > height(block(2)));
  // Khối lồng khác tên: tính theo khối ngoài.
  assert.equal(height(`\\begin{cases}${block(2)}\\end{cases}`), height(block(2, "cases")));
});
