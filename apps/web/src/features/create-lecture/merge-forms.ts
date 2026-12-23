/** Gộp bản đang gõ với bản mới trên máy chủ khi bài nháp bị sửa ở hai nơi. Chỉ là hàm thuần. */
import type { DraftForm } from "./draft-form";
import type { LessonValues } from "./lesson-values";

/** Một ô cả hai nơi cùng sửa: form giữ chữ đang gõ, còn đây là nội dung của bản kia. */
export interface Clash {
  label: string;
  /** null: ô chọn, không có chữ để chép lại. */
  theirs: string | null;
}

const FIELD_LABELS: Record<keyof LessonValues, string> = {
  title: "Tên bài",
  gradeLevel: "Lớp",
  durationMinutes: "Số phút",
  objectives: "Yêu cầu cần đạt",
  subjectPack: "Môn học",
  includeImages: "Chừa chỗ cho hình minh họa",
  language: "Ngôn ngữ của bài",
  renderOptions: "Tùy chỉnh thêm",
};
const TYPED_FIELDS: (keyof LessonValues)[] = [
  "title",
  "gradeLevel",
  "durationMinutes",
  "objectives",
];

function same(a: unknown, b: unknown): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

function sourceOf({ material, pages }: DraftForm) {
  return [material?.id ?? null, pages.pageStart, pages.pageEnd];
}

/** Ô nào giáo viên vừa sửa so với lần lưu trước (`base`) thì giữ, ô còn lại lấy bản mới. */
export function mergeForms(
  base: DraftForm,
  mine: DraftForm,
  theirs: DraftForm
): { form: DraftForm; clashes: Clash[] } {
  const clashes: Clash[] = [];
  const keepMine = (label: string, versions: unknown[], theirText: string | null) => {
    const [before, typed, latest] = versions;
    if (same(before, typed)) return false;
    if (!same(before, latest) && !same(typed, latest)) clashes.push({ label, theirs: theirText });
    return true;
  };

  const kept: Partial<LessonValues> = {};
  for (const key of Object.keys(FIELD_LABELS) as (keyof LessonValues)[]) {
    const theirText = TYPED_FIELDS.includes(key) ? String(theirs.values[key]) : null;
    const versions = [base.values[key], mine.values[key], theirs.values[key]];
    if (keepMine(FIELD_LABELS[key], versions, theirText)) {
      Object.assign(kept, { [key]: mine.values[key] });
    }
  }
  const sources = [base, mine, theirs].map(sourceOf);
  const source = keepMine("Tài liệu và khoảng trang", sources, null) ? mine : theirs;

  return {
    form: {
      values: { ...theirs.values, ...kept },
      material: source.material,
      pages: source.pages,
    },
    clashes,
  };
}
