/** Hàm thuần xử lý từ, cách đọc và kiểm tra đầu vào (dùng chung cho UI và unit test). */

export const MAX_TERM_LENGTH = 120;
export const MAX_READING_LENGTH = 200;
export const NORMAL_READING_LABEL = "Đọc như bình thường";

export interface PronunciationValidation {
  term: string;
  reading: string | null;
  termError: string | null;
  readingError: string | null;
  canPreview: boolean;
  canSave: boolean;
}

export interface ValidatePronunciationOptions {
  requireReading?: boolean;
}

const ANCHOR_CHAR_RE = /^[\p{L}\p{N}\p{M}+#%]$/u;
const TOKEN_CHAR_RE = /^[\p{L}\p{N}\p{M}+#%/°._-]$/u;

/** Chuẩn hóa Unicode NFC, gộp khoảng trắng liên tiếp thành một dấu cách và cắt hai đầu. */
export function normalizeTerm(value: string): string {
  return value.normalize("NFC").replace(/\s+/g, " ").trim();
}

/** Chuẩn hóa cách đọc; null/undefined hoặc chuỗi rỗng trả về null. */
export function normalizeReading(value: string | null | undefined): string | null {
  if (value == null) return null;
  const cleaned = normalizeTerm(value);
  return cleaned || null;
}

/** Đúng khi có ít nhất một chữ cái và mọi chữ cái đều viết hoa (khớp is_all_caps_term ở Python). */
export function isAllCapsTerm(term: string): boolean {
  const letters = term.match(/\p{L}/gu);
  return Boolean(letters && letters.length > 0 && letters.every((ch) => /^\p{Lu}$/u.test(ch)));
}

/** Khóa tra cứu: mục viết hoa toàn bộ giữ nguyên chữ hoa, mục khác đưa về chữ thường. */
export function termLookupKey(term: string): string {
  const cleaned = normalizeTerm(term);
  return isAllCapsTerm(cleaned) ? cleaned : cleaned.toLowerCase();
}

/** Tìm mục đầu tiên trong danh sách khớp với từ theo đúng quy tắc khóa tra cứu. */
export function findMatchingPronunciation<T extends { term: string }>(
  entries: readonly T[],
  term: string
): T | null {
  const cleaned = normalizeTerm(term);
  if (!cleaned) return null;
  const key = termLookupKey(cleaned);
  return entries.find((entry) => termLookupKey(entry.term) === key) ?? null;
}

/** Làm sạch vùng chữ đã chọn: bỏ dấu câu, khoảng trắng ở hai đầu nhưng giữ ký hiệu kỹ thuật. */
export function cleanSelectedTerm(raw: string): string {
  const trimmed = raw
    .normalize("NFC")
    .replace(/^[^\p{L}\p{N}°]+/u, "")
    .replace(/[^\p{L}\p{N}+#%]+$/u, "");
  const cleaned = normalizeTerm(trimmed);
  return cleaned === "°" ? "" : cleaned;
}

/** Lấy từ từ vùng bôi đen hoặc từ vị trí con trỏ khi không bôi đen. */
export function extractSelectedTerm(
  text: string,
  selectionStart: number,
  selectionEnd: number
): string {
  if (!text) return "";
  const rawLo = Math.min(selectionStart, selectionEnd);
  const rawHi = Math.max(selectionStart, selectionEnd);
  const lo = Math.max(0, Math.min(text.length, rawLo));
  const hi = Math.max(0, Math.min(text.length, rawHi));

  if (lo < hi) {
    return cleanSelectedTerm(text.slice(lo, hi));
  }

  const pos = lo;
  let anchor = -1;
  if (pos < text.length && ANCHOR_CHAR_RE.test(text[pos])) {
    anchor = pos;
  } else if (pos > 0 && ANCHOR_CHAR_RE.test(text[pos - 1])) {
    anchor = pos - 1;
  }
  if (anchor === -1) return "";

  let left = anchor;
  while (left > 0 && TOKEN_CHAR_RE.test(text[left - 1])) {
    left -= 1;
  }
  let right = anchor + 1;
  while (right < text.length && TOKEN_CHAR_RE.test(text[right])) {
    right += 1;
  }
  return cleanSelectedTerm(text.slice(left, right));
}

/** Kiểm tra ô nhập Từ và Đọc là trước khi nghe thử hoặc lưu. */
export function validatePronunciationInput(
  rawTerm: string,
  rawReading: string,
  options?: ValidatePronunciationOptions
): PronunciationValidation {
  const requireReading = options?.requireReading ?? true;
  const term = normalizeTerm(rawTerm);
  const reading = normalizeReading(rawReading);

  const termError =
    term.length > MAX_TERM_LENGTH
      ? `Từ không được vượt quá ${MAX_TERM_LENGTH} ký tự.`
      : null;
  const readingError =
    reading !== null && reading.length > MAX_READING_LENGTH
      ? `Cách đọc không được vượt quá ${MAX_READING_LENGTH} ký tự.`
      : null;

  const canPreview =
    Boolean(term) && reading !== null && termError === null && readingError === null;
  const canSave =
    Boolean(term) &&
    termError === null &&
    readingError === null &&
    (!requireReading || reading !== null);

  return {
    term,
    reading,
    termError,
    readingError,
    canPreview,
    canSave,
  };
}
