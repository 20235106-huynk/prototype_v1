// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
// Test nghiệm thu, người viết code không sửa file này.
import assert from "node:assert/strict";
import test from "node:test";
import { FORMULA_SYMBOLS, insertSymbol } from "./formula-symbols.ts";

const symbol = (name) => {
  const found = FORMULA_SYMBOLS.find((item) => item.name === name);
  assert.ok(found, "thiếu ký hiệu " + name);
  return found;
};
/** Chữ có dấu | ở chỗ con trỏ, để đọc test cho dễ. */
const put = (text, start, end, name) => {
  const next = insertSymbol(text, start, end, symbol(name));
  return next.text.slice(0, next.caret) + "|" + next.text.slice(next.caret);
};

test("có đủ ký hiệu giáo viên hay dùng, mỗi ký hiệu có nhãn và tên riêng", () => {
  for (const name of [
    "Phân số", "Căn bậc hai", "Số mũ", "Chỉ số dưới", "Cộng trừ",
    "Khác", "Nhỏ hơn hoặc bằng", "Lớn hơn hoặc bằng", "Delta", "Pi",
  ]) assert.ok(symbol(name).label);
  assert.equal(new Set(FORMULA_SYMBOLS.map((item) => item.name)).size, FORMULA_SYMBOLS.length);
  assert.equal(new Set(FORMULA_SYMBOLS.map((item) => item.label)).size, FORMULA_SYMBOLS.length);
});

test("chưa bôi đen: chèn tại con trỏ và đứng ở ô trống đầu tiên", () => {
  assert.equal(put("y = ", 4, 4, "Phân số"), "y = \\frac{|}{}");
  assert.equal(put("x + 1", 1, 1, "Số mũ"), "x^{|} + 1");
  assert.equal(put("x", 1, 1, "Chỉ số dưới"), "x_{|}");
  assert.equal(put("", 0, 0, "Căn bậc hai"), "\\sqrt{|}");
});

test("đang bôi đen: phần bôi đen vào trong ký hiệu, con trỏ sang ô trống kế tiếp hoặc ra sau", () => {
  assert.equal(put("y = a+b", 4, 7, "Phân số"), "y = \\frac{a+b}{|}");
  assert.equal(put("a+b", 0, 3, "Căn bậc hai"), "\\sqrt{a+b}|");
});

test("ký hiệu rời không dính vào chữ đứng sau", () => {
  assert.equal(put("ab", 1, 1, "Cộng trừ"), "a\\pm |b");
  assert.equal(put("a b", 1, 2, "Khác"), "a\\ne |b");
});

test("ký hiệu nào cũng để lại ngoặc khít", () => {
  for (const item of FORMULA_SYMBOLS) {
    const { text } = insertSymbol("x", 1, 1, item);
    assert.equal(text.split("{").length, text.split("}").length, item.name);
  }
});
