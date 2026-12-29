/**
 * Hàm thuần cho khay sửa chữ trên màn hình hẹp.
 * Không phụ thuộc React để Node test chạy thẳng.
 */

/** Dấu đầu dòng ở đầu dòng chữ khi dán hoặc gõ nhiều dòng. */
export const BULLET_PREFIX = /^\s*[•▸*-]\s+/;

export interface KeyboardViewport {
  layoutHeight: number;
  visualHeight: number;
  visualOffsetTop: number;
  scale: number;
}

/** Khoảng cách từ đáy màn hình lên ngay phía trên bàn phím ảo. */
export function keyboardInset({
  layoutHeight,
  visualHeight,
  visualOffsetTop,
  scale,
}: KeyboardViewport): number {
  if (scale > 1.01) return 0;
  return Math.max(0, Math.round(layoutHeight - visualHeight - visualOffsetTop));
}

/**
 * Tách chữ gõ hoặc dán trong khay thành các dòng.
 * Có đúng một dấu xuống dòng và không có dấu đầu dòng thì giữ nguyên văn;
 * nhiều hơn (hoặc có dấu đầu dòng) thì bỏ dấu đầu dòng, cắt khoảng trắng và bỏ dòng trống.
 */
export function typedLines(text: string): string[] {
  const raw = text.split(/\r?\n/);
  if (raw.length === 1) return raw;
  if (raw.length === 2 && !raw.some((line) => BULLET_PREFIX.test(line))) {
    return raw;
  }
  const cleaned = raw.map((line) => line.replace(BULLET_PREFIX, "").trim()).filter(Boolean);
  return cleaned.length > 0 ? cleaned : [""];
}
