// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { searchLectures, subjectName } from "./lecture-search.ts";

const packs = [
  { id: "stem", name: "Toán – Lý – Hóa – Kỹ thuật" },
  { id: "geo", name: "Sinh học – Địa lý – KHTN" },
];
const lecture = (id, title, subject_pack) => ({ id, title, subject_pack });
const lectures = [
  lecture("1", "Mặt phẳng nghiêng", "stem"),
  lecture("2", "Hình học không gian", "stem"),
  lecture("3", "Đồng bằng sông Cửu Long", "geo"),
  lecture("4", "Bài cũ", "da-xoa"),
];
const find = (query) => searchLectures(lectures, query, (id) => subjectName(packs, id)).map((l) => l.id);

test("tên môn lấy từ danh sách gói, không có thì để trống", () => {
  assert.equal(subjectName(packs, "geo"), "Sinh học – Địa lý – KHTN");
  assert.equal(subjectName(packs, "da-xoa"), "");
  assert.equal(subjectName([], "stem"), "");
});

test("ô tìm trống thì hiện hết, giữ thứ tự", () => {
  assert.deepEqual(find(""), ["1", "2", "3", "4"]);
  assert.deepEqual(find("   "), ["1", "2", "3", "4"]);
});

test("tìm không cần gõ dấu và chữ hoa", () => {
  assert.deepEqual(find("hinh hoc"), ["2"]);
  assert.deepEqual(find("HÌNH HỌC"), ["2"]);
  assert.deepEqual(find("dong bang"), ["3"]);
  assert.deepEqual(find("Đồng"), ["3"]);
});

test("chữ gõ dạng tổ hợp vẫn khớp", () => {
  assert.deepEqual(find("Mặt phẳng".normalize("NFD")), ["1"]);
});

test("tìm theo tên môn, ghép được với tên bài", () => {
  assert.deepEqual(find("ky thuat"), ["1", "2"]);
  assert.deepEqual(find("toan nghieng"), ["1"]);
  assert.deepEqual(find("dia nghieng"), []);
});

test("không lộ mã môn khi tìm", () => {
  assert.deepEqual(find("stem"), []);
  assert.deepEqual(find("da-xoa"), []);
});
