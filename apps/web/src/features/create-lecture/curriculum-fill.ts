/** Điền thông tin từ một bài trong chương trình mà không đè chữ giáo viên tự gõ. Chỉ là hàm thuần. */
import type { CurriculumItem } from "@lecture/design-system";
import { EMPTY_LESSON, type LessonValues } from "./lesson-values";
import { defaultPages, pageRangeProblem, type PageSelection } from "./page-range";

// Hai hằng và cách đọc số trang phải giống apps/api/app/domains/lectures/curriculum_fill.py.
const MINUTES_PER_PERIOD = 45;
const PAGE_LABEL = /^\s*(?:(?:trang|tr|pp|p)\.?\s*)?(\d+)(?:\s*[-–—]\s*(\d+))?\s*$/i;

export interface ChosenLesson {
  item: CurriculumItem;
  /** Lớp của chương trình chứa bài. */
  gradeLevel: string;
}

export function suggestedPages(pageLabel: string | null, pageCount: number): PageSelection | null {
  const match = PAGE_LABEL.exec(pageLabel ?? "");
  if (!match || pageCount <= 1) return null;
  const pages = { pageStart: Number(match[1]), pageEnd: Number(match[2] ?? match[1]) };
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
  if (item.periods) {
    filled.durationMinutes = Math.min(240, Math.max(5, item.periods * MINUTES_PER_PERIOD));
  }
  return filled;
}

export interface FillPlan {
  /** Điền được ngay: các ô này trống, còn mặc định, hoặc do bài chọn trước đó điền. */
  values: Partial<LessonValues>;
  pages: PageSelection | null;
  /** Các ô giáo viên đã tự sửa: chỉ thay khi họ đồng ý. */
  conflicts: {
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
    conflicts: { labels: [], values: {}, pages: null },
  };

  for (const field of Object.keys(FIELD_LABELS) as Field[]) {
    const value = current[field];
    const untouched =
      value === EMPTY_LESSON[field] || value === before[field] || String(value).trim() === "";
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

  const pages = source && suggestedPages(chosen.item.page_label, source.pageCount);
  if (source && pages && !samePages(source.pages, pages)) {
    const old = previous && suggestedPages(previous.item.page_label, source.pageCount);
    const untouched =
      samePages(source.pages, defaultPages(source.pageCount)) ||
      (old !== null && samePages(source.pages, old));
    if (untouched) plan.pages = pages;
    else {
      plan.conflicts.labels.push("Khoảng trang");
      plan.conflicts.pages = pages;
    }
  }
  return plan;
}

function samePages(a: PageSelection, b: PageSelection): boolean {
  return a.pageStart === b.pageStart && a.pageEnd === b.pageEnd;
}
