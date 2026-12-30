/**
 * Hàm thuần cho khối Bảng kiểm (`literature.checklist`).
 * Chỉ import kiểu từ @lecture/design-system để `node --test` chạy trực tiếp.
 */
import type { BlockProblem, PackElement } from "@lecture/design-system";

export interface ChecklistElement extends PackElement {
  type: "literature.checklist";
  title?: string | null;
  items: string[];
}

export const CHECKLIST_LIMITS = {
  titleMax: 160,
  minItems: 1,
  maxItems: 8,
  itemMax: 200,
} as const;

/** Số đo cố định (khung 1920) dùng chung cho Checklist và hàm ước chiều cao. */
export const CHECKLIST_SIZES = {
  radius: 16,
  padX: 26,
  padY: 20,
  sectionGap: 14,
  titleFontSize: 26,
  titleLineHeight: 1.32,
  rowGap: 10,
  rowPadX: 18,
  rowPadY: 12,
  boxSize: 24,
  boxGap: 14,
  textFontSize: 24,
  textLineHeight: 1.42,
} as const;

const TEXT_RATIO = 0.56;
const BOLD_RATIO = 0.62;

function countLines(text: string, width: number, fontSize: number, ratio = TEXT_RATIO): number {
  const perLine = Math.max(1, Math.floor(width / (fontSize * ratio)));
  let lines = 0;
  for (const paragraph of text.normalize("NFC").split("\n")) {
    let used = -1;
    lines += 1;
    for (const word of paragraph.split(" ")) {
      const next = used + 1 + word.length;
      if (next <= perLine) {
        used = next;
        continue;
      }
      if (used >= 0) lines += 1;
      lines += Math.ceil(word.length / perLine) - 1;
      used = word.length % perLine || perLine;
    }
  }
  return lines;
}

/** Kiểm tra cấu trúc dữ liệu (kể cả khi đang sửa dở) để mở được khung sửa và vẽ an toàn. */
export function isChecklist(value: unknown): value is ChecklistElement {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const record = value as Record<string, unknown>;
  if (record.type !== "literature.checklist") return false;
  if (
    record.title !== undefined &&
    record.title !== null &&
    typeof record.title !== "string"
  ) {
    return false;
  }
  if (!Array.isArray(record.items) || !record.items.every((item) => typeof item === "string")) {
    return false;
  }
  return true;
}

/** Khối mẫu khi giáo viên bấm Thêm. */
export function newChecklist(): ChecklistElement {
  return {
    type: "literature.checklist",
    title: "Bảng kiểm",
    items: [
      "Trình bày rõ ràng, đúng trọng tâm",
      "Có dẫn chứng phù hợp",
    ],
  };
}

/** Kiểm tra dữ liệu khớp hợp đồng máy chủ; trả về danh sách lỗi theo từng ô. */
export function checklistProblems(element: ChecklistElement): BlockProblem[] {
  const problems: BlockProblem[] = [];

  if (typeof element.title === "string" && element.title.trim().length > CHECKLIST_LIMITS.titleMax) {
    problems.push({
      path: "title",
      message: `Tiêu đề tối đa ${CHECKLIST_LIMITS.titleMax} ký tự.`,
    });
  }

  if (element.items.length < CHECKLIST_LIMITS.minItems) {
    problems.push({
      path: "items",
      message: `Bảng kiểm cần ít nhất ${CHECKLIST_LIMITS.minItems} tiêu chí.`,
    });
  } else if (element.items.length > CHECKLIST_LIMITS.maxItems) {
    problems.push({
      path: "items",
      message: `Bảng kiểm tối đa ${CHECKLIST_LIMITS.maxItems} tiêu chí.`,
    });
  }

  element.items.forEach((item, idx) => {
    const trimmed = item.trim();
    if (!trimmed) {
      problems.push({
        path: `items.${idx}`,
        message: `Tiêu chí ${idx + 1} đang trống.`,
      });
    } else if (trimmed.length > CHECKLIST_LIMITS.itemMax) {
      problems.push({
        path: `items.${idx}`,
        message: `Tiêu chí ${idx + 1} tối đa ${CHECKLIST_LIMITS.itemMax} ký tự.`,
      });
    }
  });

  return problems;
}

/** Chữ thường của khối, dùng khi không vẽ được hoặc cần tóm tắt văn bản. */
export function checklistText(element: ChecklistElement): string[] {
  const out: string[] = [];
  const title = element.title?.trim();
  if (title) out.push(title);
  for (const item of element.items) {
    const trimmed = item.trim();
    if (trimmed) out.push(trimmed);
  }
  return out;
}

/** Ước chiều cao (px ở khung 1920, cỡ chữ gốc) sát với phần vẽ Checklist. */
export function checklistHeight(element: ChecklistElement, width: number): number {
  const s = CHECKLIST_SIZES;
  const innerW = Math.max(160, width - 2 * s.padX - 2);
  const title = element.title?.trim() || "Bảng kiểm";
  const titleH = countLines(title, innerW, s.titleFontSize, BOLD_RATIO) * s.titleFontSize * s.titleLineHeight;

  const textW = Math.max(100, innerW - 2 * s.rowPadX - s.boxSize - s.boxGap - 2);
  const rowHeights = element.items.map((item) => {
    const textH = countLines(item || " ", textW, s.textFontSize) * s.textFontSize * s.textLineHeight;
    return 2 * s.rowPadY + 4 + Math.max(s.boxSize, textH);
  });

  const listH =
    rowHeights.length > 0
      ? rowHeights.reduce((sum, h) => sum + h, 0) + s.rowGap * (rowHeights.length - 1)
      : 0;

  return 2 * s.padY + 4 + titleH + (listH > 0 ? s.sectionGap + listH : 0);
}
