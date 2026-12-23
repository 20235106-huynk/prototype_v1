"use client";

import { useCallback, useEffect, useRef } from "react";
import type { CurriculumItem, Material } from "@lecture/design-system";
import { suggestedPages } from "./curriculum-fill";
import { defaultPages, type PageSelection } from "./page-range";

/**
 * Nhớ khoảng trang của từng tài liệu khi màn hình còn mở, để đổi qua tài liệu khác rồi quay lại
 * không mất. `saved` là khoảng trang máy chủ đang giữ, phòng khi giáo viên đổi tài liệu trước lúc
 * tài liệu cũ tải xong. Trả về `pagesFor` lấy khoảng trang cho tài liệu sắp chuyển sang; tài liệu
 * chưa gặp thì dùng trang nguồn của bài trong chương trình (báo qua `setLesson`) nếu có.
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

  /** Dùng ref vì tải file xong có thể sau lúc giáo viên chọn bài. */
  const lesson = useRef<CurriculumItem | null>(null);
  const setLesson = useCallback((item: CurriculumItem | null) => {
    lesson.current = item;
  }, []);

  const pagesFor = (next: Material): PageSelection =>
    remembered.current.get(next.id) ??
    suggestedPages(lesson.current, next.page_count) ??
    defaultPages(next.page_count);

  return { pagesFor, setLesson };
}
