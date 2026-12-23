/** Dòng mô tả một tài liệu trong danh sách chọn. Chỉ là hàm thuần. */
import type { Material } from "@lecture/design-system";

/** Word và văn bản thường không chia trang, máy chủ ghi là 1 trang. */
const UNPAGED = /\.(docx|md|txt)$/i;

function formatSize(bytes: number): string {
  const [value, unit] = bytes < 1024 * 1024 ? [bytes / 1024, "KB"] : [bytes / 1024 / 1024, "MB"];
  return `${value.toLocaleString("vi-VN", { maximumFractionDigits: 1 })} ${unit}`;
}

export function describeMaterial(material: Material): string {
  // TODO(PR-PIPE-02): Lấy trạng thái từ indexing_status. Hiện chỉ suy được: chưa có mục nào là
  // PDF dài đang chờ chọn trang để đọc.
  const status = material.section_count > 0 ? "Sẵn sàng" : "Chọn trang để đọc";
  return [
    UNPAGED.test(material.filename) ? "Không chia trang" : `${material.page_count} trang`,
    formatSize(material.file_size),
    material.ocr_used && "OCR",
    status,
    `tải ngày ${new Date(material.created_at).toLocaleDateString("vi-VN")}`,
  ]
    .filter(Boolean)
    .join(" · ");
}
