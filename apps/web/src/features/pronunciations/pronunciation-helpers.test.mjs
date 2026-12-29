// Chạy: node --test apps/web/src/features/pronunciations/pronunciation-helpers.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import {
  MAX_READING_LENGTH,
  MAX_TERM_LENGTH,
  NORMAL_READING_LABEL,
  cleanSelectedTerm,
  extractSelectedTerm,
  findMatchingPronunciation,
  isAllCapsTerm,
  normalizeReading,
  normalizeTerm,
  termLookupKey,
  validatePronunciationInput,
} from "./pronunciation-helpers.ts";

test("hằng số giới hạn độ dài và nhãn đọc bình thường khớp hợp đồng backend", () => {
  assert.equal(MAX_TERM_LENGTH, 120);
  assert.equal(MAX_READING_LENGTH, 200);
  assert.equal(NORMAL_READING_LABEL, "Đọc như bình thường");
});

test("lấy từ từ vùng bôi đen: bỏ dấu câu, khoảng trắng hai đầu, giữ CO₂, C++, m/s và cụm nhiều từ", () => {
  assert.equal(extractSelectedTerm("Khí CO₂ là khí nhà kính.", 4, 7), "CO₂");
  assert.equal(extractSelectedTerm("Khí (CO₂).", 4, 10), "CO₂");
  assert.equal(extractSelectedTerm("Ngôn ngữ C++, tốc độ m/s.", 9, 13), "C++");
  assert.equal(extractSelectedTerm("Ngôn ngữ C++, tốc độ m/s.", 21, 25), "m/s");
  assert.equal(
    extractSelectedTerm("Tìm hiểu hàm số bậc hai, rồi vẽ đồ thị.", 9, 24),
    "hàm số bậc hai"
  );
  assert.equal(extractSelectedTerm("  \"Python\",  ", 0, 13), "Python");
  assert.equal(extractSelectedTerm("Nhiệt độ 37°C!", 9, 14), "37°C");
  assert.equal(extractSelectedTerm("Đơn vị °C.", 7, 10), "°C");
  assert.equal(extractSelectedTerm("Tăng 20%.", 5, 9), "20%");
  // Hoán đổi đầu cuối chọn vẫn lấy đúng.
  assert.equal(extractSelectedTerm("Khí CO₂ là khí.", 7, 4), "CO₂");
  // Chỉ chọn khoảng trắng hoặc dấu câu thì trả rỗng.
  assert.equal(extractSelectedTerm("   ... , !  ", 0, 12), "");
  assert.equal(cleanSelectedTerm("  «C#»! "), "C#");
  assert.equal(cleanSelectedTerm("°"), "");
});

test("lấy từ tại vị trí con trỏ khi không bôi đen", () => {
  const text = "Khí CO₂, ngôn ngữ C++ và tốc độ m/s.";

  // Con trỏ giữa từ CO₂ và ngay sau ký tự ₂ (trước dấu phẩy).
  assert.equal(extractSelectedTerm(text, 5, 5), "CO₂");
  assert.equal(extractSelectedTerm(text, 7, 7), "CO₂");

  // Con trỏ trên C++ (ở C, ở +, hoặc ngay sau ++).
  const cppStart = text.indexOf("C++");
  assert.equal(extractSelectedTerm(text, cppStart, cppStart), "C++");
  assert.equal(extractSelectedTerm(text, cppStart + 2, cppStart + 2), "C++");
  assert.equal(extractSelectedTerm(text, cppStart + 3, cppStart + 3), "C++");

  // Con trỏ trên m/s (ở m, ở /, ở s, hoặc ngay trước dấu chấm).
  const msStart = text.indexOf("m/s");
  assert.equal(extractSelectedTerm(text, msStart, msStart), "m/s");
  assert.equal(extractSelectedTerm(text, msStart + 1, msStart + 1), "m/s");
  assert.equal(extractSelectedTerm(text, msStart + 3, msStart + 3), "m/s");

  // Con trỏ ở khoảng trắng giữa hai từ hoặc sau dấu chấm câu thì trả rỗng.
  assert.equal(extractSelectedTerm("a   b", 2, 2), "");
  assert.equal(extractSelectedTerm("Khí CO₂. Tiếp", 8, 8), "");
  assert.equal(extractSelectedTerm("", 0, 0), "");
  assert.equal(extractSelectedTerm("   ", 1, 1), "");
});

test("chuẩn hóa từ và cách đọc theo NFC và gộp khoảng trắng", () => {
  const nfd = "ho\u0301a   ho\u0323c";
  assert.equal(normalizeTerm(`  ${nfd}  `), "hóa học");
  assert.equal(normalizeReading("   "), null);
  assert.equal(normalizeReading(null), null);
  assert.equal(normalizeReading(undefined), null);
  assert.equal(normalizeReading("  thai   la cô ít  "), "thai la cô ít");
});

test("quy tắc khóa tra cứu khớp term_lookup_key ở Python", () => {
  // Viết hoa toàn bộ chữ cái -> phân biệt hoa thường.
  assert.equal(isAllCapsTerm("ATP"), true);
  assert.equal(isAllCapsTerm("CO₂"), true);
  assert.equal(isAllCapsTerm("C++"), true);
  assert.equal(isAllCapsTerm("ĐNA"), true);
  assert.equal(termLookupKey("ATP"), "ATP");
  assert.equal(termLookupKey("CO₂"), "CO₂");

  // Không viết hoa toàn bộ hoặc không có chữ cái -> không phân biệt hoa thường.
  assert.equal(isAllCapsTerm("atp"), false);
  assert.equal(isAllCapsTerm("Python"), false);
  assert.equal(isAllCapsTerm("NaCl"), false);
  assert.equal(isAllCapsTerm("CO₂ khí"), false);
  assert.equal(isAllCapsTerm("20%"), false);
  assert.equal(isAllCapsTerm(""), false);

  assert.equal(termLookupKey("atp"), "atp");
  assert.equal(termLookupKey("  Python  "), "python");
  assert.equal(termLookupKey("NaCl"), "nacl");
  assert.equal(termLookupKey("Co₂"), "co₂");
  assert.notEqual(termLookupKey("ATP"), termLookupKey("atp"));
  assert.notEqual(termLookupKey("CO₂"), termLookupKey("co₂"));
});

test("tra mục đã có trong danh sách theo đúng quy tắc hoa thường và NFC", () => {
  const entries = [
    { id: "1", term: "ATP", reading: "a tê pê" },
    { id: "2", term: "Python", reading: "pai thơn" },
    { id: "3", term: "CO₂", reading: "xê ô hai" },
    { id: "4", term: "hàm số bậc hai", reading: null },
  ];

  assert.equal(findMatchingPronunciation(entries, "ATP")?.id, "1");
  assert.equal(findMatchingPronunciation(entries, "atp"), null);
  assert.equal(findMatchingPronunciation(entries, "python")?.id, "2");
  assert.equal(findMatchingPronunciation(entries, "  PYTHON  "), null);
  assert.equal(findMatchingPronunciation(entries, "CO₂")?.id, "3");
  assert.equal(findMatchingPronunciation(entries, "co₂"), null);
  assert.equal(findMatchingPronunciation(entries, "Hàm   số bậc hai")?.id, "4");
  assert.equal(findMatchingPronunciation(entries, "   "), null);
});

test("kiểm tra ô nhập Từ và Đọc là cho ô Cách đọc và trang quản lý", () => {
  // Đọc là trống -> khóa cả Nghe thử và Lưu ở ô Cách đọc (mặc định requireReading = true).
  assert.deepEqual(validatePronunciationInput("CO₂", ""), {
    term: "CO₂",
    reading: null,
    termError: null,
    readingError: null,
    canPreview: false,
    canSave: false,
  });

  // Từ trống -> khóa cả Nghe thử và Lưu.
  assert.deepEqual(validatePronunciationInput("   ", "xê ô hai"), {
    term: "",
    reading: "xê ô hai",
    termError: null,
    readingError: null,
    canPreview: false,
    canSave: false,
  });

  // Hợp lệ -> mở cả Nghe thử và Lưu.
  assert.deepEqual(validatePronunciationInput("  CO₂  ", "  xê ô hai "), {
    term: "CO₂",
    reading: "xê ô hai",
    termError: null,
    readingError: null,
    canPreview: true,
    canSave: true,
  });

  // Trang quản lý cho phép lưu reading rỗng (null) khi requireReading = false, nhưng vẫn khóa Nghe thử.
  const nullable = validatePronunciationInput("CO₂", "   ", { requireReading: false });
  assert.equal(nullable.reading, null);
  assert.equal(nullable.canPreview, false);
  assert.equal(nullable.canSave, true);

  // Vượt quá giới hạn độ dài -> báo lỗi và khóa cả hai nút.
  const longTerm = validatePronunciationInput("a".repeat(MAX_TERM_LENGTH + 1), "a");
  assert.ok(longTerm.termError);
  assert.equal(longTerm.canPreview, false);
  assert.equal(longTerm.canSave, false);

  const longReading = validatePronunciationInput("CO₂", "b".repeat(MAX_READING_LENGTH + 1));
  assert.ok(longReading.readingError);
  assert.equal(longReading.canPreview, false);
  assert.equal(longReading.canSave, false);
});
