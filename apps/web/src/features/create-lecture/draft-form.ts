/** Nội dung đang điền của bài nháp và cách đổi qua lại với dữ liệu máy chủ. Chỉ là hàm thuần. */
import type {
  CreateLecturePayload,
  Lecture,
  Material,
  SubjectPackInfo,
} from "@lecture/design-system";
import { lessonFromLecture, lessonToPayload, type LessonValues } from "./lesson-values";
import { DEFAULT_ABILITY_LEVEL } from "./pack-choices";
import { defaultPages, pageRangeProblem, type PageSelection } from "./page-range";

export interface DraftForm {
  values: LessonValues;
  material: Material | null;
  /** null: bài trên máy chủ chưa có khoảng trang. */
  pages: PageSelection | null;
}

/** Form đang hiện trên màn hình: luôn có khoảng trang để điền. */
export type VisibleForm = DraftForm & { pages: PageSelection };

/**
 * Tên đặt cho bài chưa có tên lẫn tài liệu. Phải giống DEFAULT_TITLE ở
 * apps/api/app/domains/lectures/routes_lecture.py.
 */
const UNTITLED = "Bài giảng chưa đặt tên";

/** Giáo viên đã điền gì đáng giữ lại chưa. */
export function worthSaving({ values, material }: DraftForm): boolean {
  const typed = [values.title, values.gradeLevel, values.objectives, values.teachingGoals];
  if (values.curriculumItemId !== null) return true;
  if (
    values.lessonTypeId !== "" ||
    values.abilityLevel !== DEFAULT_ABILITY_LEVEL ||
    Object.keys(values.activityMinutes).length > 0 ||
    Object.keys(values.packOptions).length > 0
  ) {
    return true;
  }
  return material !== null || typed.some((text) => text.trim() !== "");
}

/** Tài liệu có chia trang mà khoảng trang còn thiếu hoặc sai. */
function hasPageProblem({ material, pages }: DraftForm): boolean {
  if (!material || material.page_count <= 1) return false;
  return pages === null || pageRangeProblem(pages, material.page_count) !== null;
}

/** Tên bài khi giáo viên bỏ trống ô "Tên bài": lấy theo tên file. */
function automaticTitle(material: Material | null): string {
  return material?.filename.replace(/\.[^.]+$/, "").trim().slice(0, 200) || UNTITLED;
}

/** null: số phút đang gõ dở (máy chủ chỉ nhận 5 đến 240) nên chưa lưu. */
export function draftPayload(
  form: DraftForm,
  packs?: readonly SubjectPackInfo[]
): CreateLecturePayload | null {
  const { values, material, pages } = form;
  const minutes = values.durationMinutes;
  if (!Number.isInteger(minutes) || minutes < 5 || minutes > 240) return null;

  const payload: CreateLecturePayload = lessonToPayload(values, packs);
  // Luôn gửi, kể cả khi bài nháp được tạo trước lúc có file.
  payload.title ??= automaticTitle(material);
  if (!material) return payload;

  payload.material_id = material.id;
  // Khoảng trang thiếu hoặc đang sai thì chưa gửi, để máy chủ không từ chối cả bản nháp.
  if (pages && material.page_count > 1 && !hasPageProblem(form)) {
    payload.source_page_start = pages.pageStart;
    payload.source_page_end = pages.pageEnd;
  }
  return payload;
}

/** Mọi thứ đang thấy trên form có đúng là bản đã gửi lần cuối (`sent`) không. */
export function isFormSaved(
  form: DraftForm,
  sent: string,
  packs?: readonly SubjectPackInfo[]
): boolean {
  return !hasPageProblem(form) && JSON.stringify(draftPayload(form, packs)) === sent;
}

/** Đúng những gì máy chủ đang giữ. */
export function formFromLecture(lecture: Lecture, material: Material | null): DraftForm {
  const values = lessonFromLecture(lecture);
  // Tên tự đặt thì để trống ô lại, để đổi file là tên đổi theo.
  const untitled = lecture.title === automaticTitle(material);
  const { source_page_start: pageStart, source_page_end: pageEnd } = lecture;
  return {
    values: untitled ? { ...values, title: "" } : values,
    material,
    pages: pageStart && pageEnd ? { pageStart, pageEnd } : null,
  };
}

/** Điền sẵn khoảng trang mặc định nếu bài chưa có, để hiện lên form. */
export function withDefaultPages(form: DraftForm): VisibleForm {
  return { ...form, pages: form.pages ?? defaultPages(form.material?.page_count ?? 1) };
}
