import type { Material } from "@lecture/design-system";
import { readMaterialPages } from "@/lib/api";
import { hasUnreadPages, type PageSelection } from "./page-range";

/** Tài liệu dài chỉ được đọc theo khoảng: đọc nốt các trang đã chọn mà chưa đọc. */
export async function readChosenPages(
  token: string,
  material: Material,
  pages: PageSelection
): Promise<Material> {
  if (!hasUnreadPages(material, pages)) return material;
  return readMaterialPages(token, material.id, {
    page_start: pages.pageStart,
    page_end: pages.pageEnd,
  });
}
