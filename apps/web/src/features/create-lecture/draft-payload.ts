/** Dữ liệu của bài nháp gửi lên máy chủ. Chỉ là hàm thuần. */
import type { CreateLecturePayload, Material } from "@lecture/design-system";
import { lessonToPayload, type LessonValues } from "./lesson-values";
import { pageRangeProblem, type PageSelection } from "./page-range";

/** Giáo viên đã điền gì đáng giữ lại chưa. */
export function worthSaving(values: LessonValues, material: Material | null): boolean {
  const typed = [values.title, values.gradeLevel, values.objectives];
  return material !== null || typed.some((text) => text.trim() !== "");
}

/** null: số phút đang gõ dở (máy chủ chỉ nhận 5 đến 240) nên chưa lưu. */
export function draftPayload(
  values: LessonValues,
  material: Material | null,
  pages: PageSelection
): CreateLecturePayload | null {
  const minutes = values.durationMinutes;
  if (!Number.isInteger(minutes) || minutes < 5 || minutes > 240) return null;

  const payload: CreateLecturePayload = lessonToPayload(values);
  if (!material) return payload;

  payload.material_id = material.id;
  // Bỏ trống tên thì lấy theo tên file, kể cả khi bài nháp được tạo trước lúc có file.
  payload.title ??= material.filename.replace(/\.[^.]+$/, "").slice(0, 200);
  // Khoảng trang đang sai thì chưa gửi, để máy chủ không từ chối cả bản nháp.
  if (material.page_count > 1 && !pageRangeProblem(pages, material.page_count)) {
    payload.source_page_start = pages.pageStart;
    payload.source_page_end = pages.pageEnd;
  }
  return payload;
}
