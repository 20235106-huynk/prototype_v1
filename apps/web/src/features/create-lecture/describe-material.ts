/** Dòng mô tả một tài liệu trong danh sách chọn. Chỉ là hàm thuần. */
import type { Material } from "@lecture/design-system";

/** Word và văn bản thường không chia trang, máy chủ ghi là 1 trang. */
const UNPAGED = /\.(docx|md|txt)$/i;

function formatSize(bytes: number): string {
  const [value, unit] = bytes < 1024 * 1024 ? [bytes / 1024, "KB"] : [bytes / 1024 / 1024, "MB"];
  return `${value.toLocaleString("vi-VN", { maximumFractionDigits: 1 })} ${unit}`;
}

export function pageCountLabel(material: Material): string {
  return UNPAGED.test(material.filename) ? "Không chia trang" : `${material.page_count} trang`;
}

function readingStatus(material: Material): string {
  if (material.indexing_status === "processing") return "Đang đọc";
  if (material.indexing_status === "failed") return "Lần đọc gần nhất bị lỗi";
  // pages_read rỗng mà đã có mục là tài liệu cũ, đã đọc cả file (xem hasUnreadPages).
  const pagesRead = material.pages_read.reduce(
    (total, range) => total + range.page_end - range.page_start + 1,
    0
  );
  if (pagesRead > 0 && pagesRead < material.page_count) {
    return `Đã đọc ${pagesRead}/${material.page_count} trang`;
  }
  return material.section_count > 0 ? "Sẵn sàng" : "Chọn trang để đọc";
}

export function describeMaterial(material: Material): string {
  return [
    pageCountLabel(material),
    formatSize(material.file_size),
    material.ocr_used && "OCR",
    readingStatus(material),
    `tải ngày ${new Date(material.created_at).toLocaleDateString("vi-VN")}`,
  ]
    .filter(Boolean)
    .join(" · ");
}
