/** Điền thông tin từ một bài trong chương trình mà không đè chữ giáo viên tự gõ. Chỉ là hàm thuần. */
import type { CurriculumItem } from "@lecture/design-system";
import { EMPTY_LESSON, type LessonValues } from "./lesson-values";
import { defaultPages, pageRangeProblem, type PageSelection } from "./page-range";

export interface ChosenLesson {
  item: CurriculumItem;
  /** Lớp của chương trình chứa bài. */
  gradeLevel: string;
}

/** Trang nguồn của bài, nếu có và hợp với tài liệu dài `pageCount` trang. */
export function suggestedPages(
  item: CurriculumItem | null,
  pageCount: number
): PageSelection | null {
  if (!item?.suggested_page_start || !item.suggested_page_end || pageCount <= 1) return null;
  const pages = { pageStart: item.suggested_page_start, pageEnd: item.suggested_page_end };
  return pageRangeProblem(pages, pageCount) ? null : pages;
}

const FIELD_LABELS = {
  title: "Tên bài",
  gradeLevel: "Lớp",
  durationMinutes: "Số phút",
  objectives: "Yêu cầu cần đạt",
};

type Field = keyof typeof FIELD_LABELS;
type Filled = Partial<Pick<LessonValues, Field>>;

/** Những ô bài này điền được. Ô chương trình để trống thì không có. */
function filledBy({ item, gradeLevel }: ChosenLesson): Filled {
  const filled: Filled = {};
  const title = item.lesson_title.trim().slice(0, 200).trim();
  if (title) filled.title = title;
  if (gradeLevel) filled.gradeLevel = gradeLevel;
  if (item.objectives.length) filled.objectives = item.objectives.join("\n");
  if (item.duration_minutes) filled.durationMinutes = item.duration_minutes;
  return filled;
}

export interface FillPlan {
  /** Điền được ngay: các ô này trống, còn mặc định, hoặc do bài chọn trước đó điền. */
  values: Partial<LessonValues>;
  pages: PageSelection | null;
  /** Bài mới không có trang nguồn dùng được, nên khoảng trang đang chọn vẫn là của trước đó. */
  keepsOldPages: boolean;
  /** Các ô đang có nội dung khác: chỉ thay khi giáo viên đồng ý. */
  conflicts: {
    /** Tên các ô trong `values`. */
    labels: string[];
    values: Partial<LessonValues>;
    pages: PageSelection | null;
  };
}

export function planFill(
  current: LessonValues,
  chosen: ChosenLesson,
  previous: ChosenLesson | null,
  source: { pageCount: number; pages: PageSelection } | null
): FillPlan {
  const next = filledBy(chosen);
  const before = previous ? filledBy(previous) : {};
  const plan: FillPlan = {
    values: {},
    pages: null,
    keepsOldPages: false,
    conflicts: { labels: [], values: {}, pages: null },
  };

  for (const field of Object.keys(FIELD_LABELS) as Field[]) {
    const value = current[field];
    const isDefault =
      value === EMPTY_LESSON[field] && !(field === "durationMinutes" && current.minutesTyped);
    const untouched = isDefault || value === before[field] || String(value).trim() === "";
    if (next[field] === undefined) {
      // Đổi bài thì không giữ nội dung của bài cũ.
      if (before[field] !== undefined && value === before[field]) {
        Object.assign(plan.values, { [field]: EMPTY_LESSON[field] });
      }
    } else if (value !== next[field]) {
      if (untouched) Object.assign(plan.values, { [field]: next[field] });
      else {
        plan.conflicts.labels.push(FIELD_LABELS[field]);
        Object.assign(plan.conflicts.values, { [field]: next[field] });
      }
    }
  }

  if (!source || source.pageCount <= 1) return plan;
  const isDefault = samePages(source.pages, defaultPages(source.pageCount));
  const pages = suggestedPages(chosen.item, source.pageCount);
  if (!pages) plan.keepsOldPages = !isDefault;
  else if (!samePages(source.pages, pages)) {
    const old = previous && suggestedPages(previous.item, source.pageCount);
    if (isDefault || (old && samePages(source.pages, old))) plan.pages = pages;
    else plan.conflicts.pages = pages;
  }
  return plan;
}

export function samePages(a: PageSelection, b: PageSelection): boolean {
  return a.pageStart === b.pageStart && a.pageEnd === b.pageEnd;
}
