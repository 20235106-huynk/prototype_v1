/** Khoảng trang giáo viên chọn: kiểm tra và suy ra việc cần làm. Chỉ là hàm thuần. */
import type { Material, PageRange } from "@lecture/design-system";

/** Phải giống OCR_MAX_PAGES của máy chủ (apps/api/app/core/config.py, đổi được bằng .env). */
export const MAX_PAGES = 30;

export interface PageSelection {
  pageStart: number;
  pageEnd: number;
}

export function defaultPages(pageCount: number): PageSelection {
  return { pageStart: 1, pageEnd: Math.min(pageCount, MAX_PAGES) };
}

/** Số trang nguyên và có trong file. */
export function isPageInFile(page: number, pageCount: number): boolean {
  return Number.isInteger(page) && page >= 1 && page <= pageCount;
}

/** Câu báo lỗi của khoảng trang đang chọn; khoảng hợp lệ thì trả null. */
export function pageRangeProblem(pages: PageSelection, pageCount: number): string | null {
  const { pageStart, pageEnd } = pages;
  if (!isPageInFile(pageStart, pageCount) || !isPageInFile(pageEnd, pageCount)) {
    return `Bạn nhập số trang từ 1 đến ${pageCount}.`;
  }
  if (pageStart > pageEnd) return "Trang đầu phải đứng trước trang cuối.";
  const count = pageEnd - pageStart + 1;
  if (count > MAX_PAGES) {
    return `Bạn đang chọn ${count} trang. Mỗi bài chọn tối đa ${MAX_PAGES} trang.`;
  }
  return null;
}

/** Còn trang nào trong khoảng chọn mà máy chủ chưa đọc chữ không. */
export function hasUnreadPages(material: Material, pages: PageSelection): boolean {
  if (material.page_count <= 1) return false;
  // Tài liệu tải lên trước khi có pages_read: máy chủ coi là đã đọc cả file.
  if (material.section_count > 0 && material.pages_read.length === 0) return false;
  for (let page = pages.pageStart; page <= pages.pageEnd; page++) {
    const read = material.pages_read.some(
      (range: PageRange) => range.page_start <= page && page <= range.page_end
    );
    if (!read) return true;
  }
  return false;
}

/** Máy chủ chỉ tạo được ảnh xem trước cho PDF và ảnh. */
export function canPreview(filename: string): boolean {
  return /\.(pdf|png|jpe?g|webp)$/i.test(filename);
}
