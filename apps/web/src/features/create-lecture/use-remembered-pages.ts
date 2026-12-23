"use client";

import { useEffect, useRef } from "react";
import type { Material } from "@lecture/design-system";
import { defaultPages, type PageSelection } from "./page-range";

/**
 * Nhớ khoảng trang của từng tài liệu khi màn hình còn mở, để đổi qua tài liệu khác rồi quay lại
 * không mất. `saved` là khoảng trang máy chủ đang giữ, phòng khi giáo viên đổi tài liệu trước lúc
 * tài liệu cũ tải xong. Trả về hàm lấy khoảng trang cho tài liệu sắp chuyển sang;
 * tài liệu chưa gặp thì dùng `suggested` (trang nguồn của bài trong chương trình) nếu có.
 */
export function useRememberedPages(
  material: Material | null,
  pages: PageSelection,
  saved?: { materialId: string; pages: PageSelection }
) {
  const remembered = useRef(
    new Map<string, PageSelection>(saved ? [[saved.materialId, saved.pages]] : [])
  );
  useEffect(() => {
    if (material) remembered.current.set(material.id, pages);
  }, [material, pages]);

  return (next: Material, suggested: PageSelection | null = null): PageSelection =>
    remembered.current.get(next.id) ?? suggested ?? defaultPages(next.page_count);
}
