/**
 * Hàm thuần so sánh và tính phiên bản cho bản nháp ở bước Chuẩn bị.
 * Không dùng React hay import chạy thật để chạy kiểm tra trực tiếp bằng Node.
 */
import type { LessonValues } from "@/features/create-lecture/lesson-values";

export interface LessonSnapshot {
  lesson: LessonValues;
  materialId: string | null;
  pageStart: number | null;
  pageEnd: number | null;
}

export interface LessonDraft {
  lectureId: string;
  values: LessonValues;
  base: LessonSnapshot;
  baseVersion: number;
}

function sameValue(a: unknown, b: unknown): boolean {
  if (Object.is(a, b)) return true;
  if (a === null || b === null || typeof a !== "object" || typeof b !== "object") {
    return false;
  }
  if (Array.isArray(a) || Array.isArray(b)) {
    if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
    return a.every((item, index) => sameValue(item, b[index]));
  }
  const objA = a as Record<string, unknown>;
  const objB = b as Record<string, unknown>;
  const keysA = Object.keys(objA);
  const keysB = Object.keys(objB);
  if (keysA.length !== keysB.length) return false;
  return keysA.every(
    (key) => Object.prototype.hasOwnProperty.call(objB, key) && sameValue(objA[key], objB[key])
  );
}

/** So nội dung hai bản ghi, bỏ qua thứ tự khóa của object nhưng giữ thứ tự mảng. */
export function sameSnapshot(a: LessonSnapshot, b: LessonSnapshot): boolean {
  return sameValue(a, b);
}

/**
 * Chỉ phần khác của bài đổi (dàn ý, slide...) thì gửi phiên bản mới nhất để lưu trơn tru;
 * thông tin tiết dạy hoặc nguồn đã đổi ở nơi khác thì giữ số cũ để máy chủ báo 409.
 */
export function versionToSend(
  draft: LessonDraft | null,
  server: LessonSnapshot,
  serverVersion: number
): number {
  if (!draft || sameSnapshot(server, draft.base)) return serverVersion;
  return draft.baseVersion;
}

/** Bản nháp đang xung đột với bản trên máy chủ nếu số phiên bản gửi đi không còn khớp. */
export function isConflicted(
  draft: LessonDraft | null,
  server: LessonSnapshot,
  serverVersion: number
): boolean {
  return draft !== null && versionToSend(draft, server, serverVersion) !== serverVersion;
}
