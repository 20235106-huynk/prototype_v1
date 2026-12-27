/** Bảng đang sửa của một chương trình và cách đổi qua lại với dữ liệu máy chủ. Chỉ là hàm thuần. */
import type { CurriculumDetail, UpdateCurriculumPayload } from "@lecture/design-system";

export interface Row {
  /** Khóa của dòng trên màn hình; dòng mới chưa có id của máy chủ. */
  key: string;
  id?: string;
  topic: string;
  lessonTitle: string;
  /** Giữ nguyên chữ đang gõ; kiểm tra lúc lưu. */
  periods: string;
  /** Mỗi dòng một ý. */
  objectives: string;
  pageLabel: string;
}

export interface TableDraft {
  name: string;
  subjectName: string;
  gradeLevel: string;
  rows: Row[];
}

/** Phải giống MAX_ITEMS ở apps/api/app/domains/curricula/schemas.py. */
const MAX_ROWS = 500;

let newRowCount = 0;

export function emptyRow(): Row {
  newRowCount++;
  return {
    key: `new-${newRowCount}`,
    topic: "",
    lessonTitle: "",
    periods: "",
    objectives: "",
    pageLabel: "",
  };
}

export function draftFrom(curriculum: CurriculumDetail): TableDraft {
  return {
    name: curriculum.name,
    subjectName: curriculum.subject_name,
    gradeLevel: curriculum.grade_level,
    rows: curriculum.items.map((item) => ({
      key: item.id,
      id: item.id,
      topic: item.topic,
      lessonTitle: item.lesson_title,
      periods: item.periods?.toString() ?? "",
      objectives: item.objectives.join("\n"),
      pageLabel: item.page_label ?? "",
    })),
  };
}

/** Dòng mới thêm mà chưa gõ gì thì không lưu. */
function isBlankNewRow({ key, id, ...cells }: Row): boolean {
  return !id && Object.values(cells).every((cell) => !cell.trim());
}

function isPeriods(text: string): boolean {
  return text.trim() === "" || /^[1-9]\d{0,2}$/.test(text.trim());
}

/** Câu báo lỗi khiến chưa lưu được; không có lỗi thì trả null. */
export function draftProblem(draft: TableDraft, status: "draft" | "ready"): string | null {
  if (!draft.name.trim()) return "Bạn đặt tên cho chương trình.";
  const wrong = draft.rows.findIndex((row) => !isPeriods(row.periods));
  if (wrong >= 0) return `Số tiết ở dòng ${wrong + 1} phải là số từ 1 đến 999, hoặc để trống.`;
  const count = draft.rows.filter((row) => !isBlankNewRow(row)).length;
  if (count > MAX_ROWS) {
    return `Bảng có ${count} dòng, tối đa là ${MAX_ROWS}. Bạn xóa bớt hoặc tách làm hai chương trình.`;
  }
  if (status === "ready" && !draft.rows.some((row) => row.lessonTitle.trim())) {
    return "Cần ít nhất một bài có tên trước khi dùng.";
  }
  return null;
}

export function toPayload(
  draft: TableDraft,
  curriculum: CurriculumDetail,
  status: "draft" | "ready"
): UpdateCurriculumPayload {
  return {
    name: draft.name.trim(),
    subject_name: draft.subjectName.trim(),
    grade_level: draft.gradeLevel.trim(),
    lesson_structure: curriculum.lesson_structure,
    items: draft.rows
      .filter((row) => !isBlankNewRow(row))
      .map((row, index) => ({
        id: row.id,
        item_index: index,
        topic: row.topic.trim(),
        lesson_title: row.lessonTitle.trim(),
        periods: row.periods.trim() ? Number(row.periods) : null,
        objectives: row.objectives.split("\n").map((line) => line.trim()).filter(Boolean),
        page_label: row.pageLabel.trim() || null,
      })),
    status,
    is_public: curriculum.is_public,
  };
}
