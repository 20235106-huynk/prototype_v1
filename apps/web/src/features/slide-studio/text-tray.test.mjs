// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
// Test nghiệm thu, người viết code không sửa file này.
import assert from "node:assert/strict";
import test from "node:test";
import { keyboardInset, typedLines } from "./text-tray.ts";

const view = (fields = {}) => ({ layoutHeight: 844, visualHeight: 844, visualOffsetTop: 0, scale: 1, ...fields });

test("khay nằm ngay trên bàn phím ảo", () => {
  assert.equal(keyboardInset(view()), 0, "không có bàn phím");
  assert.equal(keyboardInset(view({ visualHeight: 508 })), 336, "bàn phím che đáy");
  // iOS kéo cả vùng nhìn lên khi mở bàn phím.
  assert.equal(keyboardInset(view({ visualHeight: 508, visualOffsetTop: 120 })), 216);
  assert.equal(keyboardInset(view({ visualHeight: 900 })), 0, "không bao giờ âm");
  assert.equal(keyboardInset(view({ visualHeight: 508.4 })), 336, "số tròn");
});

test("đang phóng to trang bằng hai ngón thì không tính là bàn phím", () => {
  assert.equal(keyboardInset(view({ visualHeight: 422, visualOffsetTop: 100, scale: 2 })), 0);
});

test("chữ có xuống dòng thì tách thành các ý", () => {
  assert.deepEqual(typedLines("một ý"), ["một ý"]);
  assert.deepEqual(typedLines("đầu\ncuối"), ["đầu", "cuối"], "Enter ở giữa");
  assert.deepEqual(typedLines("đầu\n"), ["đầu", ""], "Enter ở cuối tạo ý trống để gõ tiếp");
  assert.deepEqual(typedLines("\ncuối"), ["", "cuối"]);
  assert.deepEqual(typedLines("a\r\nb"), ["a", "b"]);
  assert.deepEqual(typedLines(""), [""]);
});

test("dán nhiều dòng thì bỏ dấu đầu dòng và dòng trống", () => {
  assert.deepEqual(typedLines("• một\n\n- hai\n* ba\n"), ["một", "hai", "ba"]);
});
