/** Tìm và chọn hình trong kho (PR-LIB-06). */
import assert from "node:assert/strict";
import { test } from "node:test";
import { PAGE_SIZE, elementQuery, mergePage, subjectChoices } from "./element-library.ts";

test("chỉ gửi những bộ lọc đang dùng", () => {
  assert.equal(elementQuery({}), `limit=${PAGE_SIZE}&offset=0`);
  const params = new URLSearchParams(
    elementQuery({ subjectPack: "languages", kind: "sticker", q: "  quả tim & phổi ", offset: 24 })
  );
  assert.deepEqual(Object.fromEntries(params), {
    subject_pack: "languages",
    kind: "sticker",
    q: "quả tim & phổi",
    limit: String(PAGE_SIZE),
    offset: "24",
  });
  assert.equal(new URLSearchParams(elementQuery({ q: "   " })).has("q"), false);
  // Máy chủ nhận tối đa 50 hình mỗi trang.
  assert.ok(PAGE_SIZE <= 50);
});

test("trang sau nối vào trang trước, hình trùng chỉ hiện một lần", () => {
  const a = { id: "a", title: "cũ" };
  const b = { id: "b", title: "B" };
  const c = { id: "c", title: "C" };
  // Có người vừa thêm hình nên trang sau lặp lại hình cuối của trang trước.
  assert.deepEqual(mergePage([a, b], [b, c]), [a, b, c]);
  assert.deepEqual(mergePage([], [a]), [a]);
});

test("môn của bài đứng đầu danh sách lọc", () => {
  const packs = [
    { id: "general", name: "Chung" },
    { id: "languages", name: "Ngoại ngữ" },
  ];
  assert.deepEqual(subjectChoices(packs, "languages"), [
    { value: "languages", label: "Ngoại ngữ (môn của bài)" },
    { value: "", label: "Tất cả các môn" },
    { value: "general", label: "Chung" },
  ]);
  // Danh sách môn chưa tải xong, hoặc gói môn đã bị xóa.
  assert.deepEqual(subjectChoices([], "custom-x"), [
    { value: "custom-x", label: "Môn của bài" },
    { value: "", label: "Tất cả các môn" },
  ]);
});
