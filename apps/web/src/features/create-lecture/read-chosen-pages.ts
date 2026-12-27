import type { Material } from "@lecture/design-system";
import { readMaterialPages } from "@/lib/api";
import { hasUnreadPages, type PageSelection } from "./page-range";

/**
 * Đọc nốt các trang đã chọn mà chưa đọc. Nhiều trang phải quét thì máy chủ đọc nền, nên kết quả có
 * thể còn "processing"; tài liệu đang được đọc sẵn thì trả nguyên, đợi xong rồi gọi lại.
 */
export async function readChosenPages(
  token: string,
  material: Material,
  pages: PageSelection
): Promise<Material> {
  if (material.indexing_status === "processing" || !hasUnreadPages(material, pages)) {
    return material;
  }
  return readMaterialPages(token, material.id, {
    page_start: pages.pageStart,
    page_end: pages.pageEnd,
  });
}
