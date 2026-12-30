/**
 * Hàm thuần cho khối Đoạn trích có chú giải (`literature.annotated_excerpt`).
 * Chỉ import kiểu từ @lecture/design-system để `node --test` chạy trực tiếp.
 */
import type { BlockProblem, PackElement } from "@lecture/design-system";

export interface ExcerptNote {
  target: string;
  text: string;
}

export interface AnnotatedExcerptElement extends PackElement {
  type: "literature.annotated_excerpt";
  title?: string | null;
  author?: string | null;
  lines: string[];
  notes: ExcerptNote[];
}

export interface LinePart {
  text: string;
  note: number | null;
}

export const EXCERPT_LIMITS = {
  titleMax: 160,
  authorMax: 160,
  minLines: 1,
  maxLines: 16,
  lineMax: 600,
  maxNotes: 6,
  targetMax: 160,
  noteTextMax: 300,
} as const;

/** Số đo cố định (khung 1920) dùng chung cho AnnotatedExcerpt và hàm ước chiều cao. */
export const EXCERPT_SIZES = {
  radius: 16,
  borderLeft: 6,
  padX: 28,
  padY: 22,
  sectionGap: 16,
  headerPadBottom: 12,
  titleFontSize: 30,
  titleLineHeight: 1.32,
  authorFontSize: 24,
  authorLineHeight: 1.35,
  twoColMinWidth: 920,
  colGap: 24,
  leftColRatio: 1.35,
  rightColRatio: 1,
  lineFontSize: 34,
  lineLineHeight: 1.5,
  lineGap: 4,
  stanzaGap: 24,
  badgeFontSize: 17,
  noteGap: 12,
  notePadX: 16,
  notePadY: 12,
  noteNumSize: 30,
  noteNumGap: 10,
  noteFontSize: 25,
  noteLineHeight: 1.4,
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

function isOptionalString(value: unknown): value is string | null | undefined {
  return value === undefined || value === null || typeof value === "string";
}

function isNote(value: unknown): value is ExcerptNote {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const record = value as Record<string, unknown>;
  return typeof record.target === "string" && typeof record.text === "string";
}

/** Kiểm tra cấu trúc dữ liệu (kể cả khi đang sửa dở) để mở được khung sửa và vẽ an toàn. */
export function isExcerpt(value: unknown): value is AnnotatedExcerptElement {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const record = value as Record<string, unknown>;
  if (record.type !== "literature.annotated_excerpt") return false;
  if (!isOptionalString(record.title) || !isOptionalString(record.author)) return false;
  if (!Array.isArray(record.lines) || !record.lines.every((line) => typeof line === "string")) {
    return false;
  }
  if (!Array.isArray(record.notes) || !record.notes.every(isNote)) {
    return false;
  }
  return true;
}

/** Khối mẫu khi giáo viên bấm Thêm. */
export function newExcerpt(): AnnotatedExcerptElement {
  return {
    type: "literature.annotated_excerpt",
    title: "Đoạn trích mới",
    author: "Tác giả",
    lines: [
      "Dòng thơ hoặc câu văn đầu tiên",
      "Dòng tiếp theo của đoạn trích",
    ],
    notes: [
      {
        target: "câu văn đầu tiên",
        text: "Chú giải ý nghĩa hoặc biện pháp tu từ",
      },
    ],
  };
}

/** Kiểm tra dữ liệu khớp hợp đồng máy chủ; trả về danh sách lỗi theo từng ô. */
export function excerptProblems(element: AnnotatedExcerptElement): BlockProblem[] {
  const problems: BlockProblem[] = [];

  if (typeof element.title === "string" && element.title.trim().length > EXCERPT_LIMITS.titleMax) {
    problems.push({
      path: "title",
      message: `Tên đoạn trích tối đa ${EXCERPT_LIMITS.titleMax} ký tự.`,
    });
  }

  if (typeof element.author === "string" && element.author.trim().length > EXCERPT_LIMITS.authorMax) {
    problems.push({
      path: "author",
      message: `Tên tác giả tối đa ${EXCERPT_LIMITS.authorMax} ký tự.`,
    });
  }

  const hasNonEmptyLine = element.lines.some((line) => line.trim().length > 0);
  if (element.lines.length < EXCERPT_LIMITS.minLines || !hasNonEmptyLine) {
    problems.push({
      path: "lines",
      message: "Đoạn trích cần ít nhất một dòng có chữ.",
    });
  } else if (element.lines.length > EXCERPT_LIMITS.maxLines) {
    problems.push({
      path: "lines",
      message: `Đoạn trích tối đa ${EXCERPT_LIMITS.maxLines} dòng.`,
    });
  } else {
    const tooLongIdx = element.lines.findIndex((line) => line.length > EXCERPT_LIMITS.lineMax);
    if (tooLongIdx !== -1) {
      problems.push({
        path: "lines",
        message: `Dòng ${tooLongIdx + 1} tối đa ${EXCERPT_LIMITS.lineMax} ký tự.`,
      });
    }
  }

  if (element.notes.length > EXCERPT_LIMITS.maxNotes) {
    problems.push({
      path: "notes",
      message: `Tối đa ${EXCERPT_LIMITS.maxNotes} chú giải.`,
    });
  }

  const lowerLines = element.lines.map((line) => line.normalize("NFC").toLowerCase());

  element.notes.forEach((note, idx) => {
    const target = note.target.trim();
    if (!target) {
      problems.push({
        path: `notes.${idx}.target`,
        message: "Nhập cụm từ cần chú giải.",
      });
    } else if (target.length > EXCERPT_LIMITS.targetMax) {
      problems.push({
        path: `notes.${idx}.target`,
        message: `Cụm từ tối đa ${EXCERPT_LIMITS.targetMax} ký tự.`,
      });
    } else {
      const needle = target.normalize("NFC").toLowerCase();
      if (!lowerLines.some((line) => line.includes(needle))) {
        problems.push({
          path: `notes.${idx}.target`,
          message: "Cụm từ này không có trong đoạn trích.",
          // Máy chủ vẫn nhận, nên không giữ cả bộ slide lại vì một chú giải lệch.
          blocking: false,
        });
      }
    }

    const text = note.text.trim();
    if (!text) {
      problems.push({
        path: `notes.${idx}.text`,
        message: "Nhập nội dung chú giải.",
      });
    } else if (text.length > EXCERPT_LIMITS.noteTextMax) {
      problems.push({
        path: `notes.${idx}.text`,
        message: `Chú giải tối đa ${EXCERPT_LIMITS.noteTextMax} ký tự.`,
      });
    }
  });

  return problems;
}

/**
 * Tách một dòng thành các đoạn thường và đoạn được chú giải (không phân biệt hoa thường).
 * Khi hai cụm từ chồng nhau, ưu tiên cụm từ xuất hiện sớm hơn để giữ nguyên văn bản.
 */
export function markLine(line: string, notes: readonly ExcerptNote[]): LinePart[] {
  if (!line) return [{ text: "", note: null }];

  const targets = notes
    .map((note, index) => ({
      index,
      needle: note.target.trim().normalize("NFC").toLowerCase(),
    }))
    .filter((entry) => entry.needle.length > 0);

  if (targets.length === 0) {
    return [{ text: line, note: null }];
  }

  const normalized = line.normalize("NFC");
  const lower = normalized.toLowerCase();
  const parts: LinePart[] = [];
  let cursor = 0;

  while (cursor < normalized.length) {
    let bestStart = -1;
    let bestLen = 0;
    let bestNote = -1;

    for (const { index, needle } of targets) {
      const found = lower.indexOf(needle, cursor);
      if (found === -1) continue;
      if (bestStart === -1 || found < bestStart) {
        bestStart = found;
        bestLen = needle.length;
        bestNote = index;
      }
    }

    if (bestStart === -1) {
      parts.push({ text: normalized.slice(cursor), note: null });
      break;
    }

    if (bestStart > cursor) {
      parts.push({ text: normalized.slice(cursor, bestStart), note: null });
    }
    parts.push({
      text: normalized.slice(bestStart, bestStart + bestLen),
      note: bestNote,
    });
    cursor = bestStart + bestLen;
  }

  return parts.length > 0 ? parts : [{ text: line, note: null }];
}

/** Chữ thường của khối, dùng khi không vẽ được hoặc cần tóm tắt văn bản. */
export function excerptText(element: AnnotatedExcerptElement): string[] {
  const out: string[] = [];
  const title = element.title?.trim();
  const author = element.author?.trim();
  if (title && author) out.push(`${title} — ${author}`);
  else if (title) out.push(title);
  else if (author) out.push(author);

  for (const line of element.lines) {
    const trimmed = line.trim();
    if (trimmed) out.push(trimmed);
  }

  element.notes.forEach((note, idx) => {
    const target = note.target.trim();
    const text = note.text.trim();
    if (target && text) out.push(`${idx + 1}. ${target}: ${text}`);
    else if (target) out.push(`${idx + 1}. ${target}`);
    else if (text) out.push(`${idx + 1}. ${text}`);
  });

  return out;
}

/** Ước chiều cao (px ở khung 1920, cỡ chữ gốc) sát với phần vẽ AnnotatedExcerpt. */
export function excerptHeight(element: AnnotatedExcerptElement, width: number): number {
  const s = EXCERPT_SIZES;
  const innerW = Math.max(200, width - 2 * s.padX - s.borderLeft - 2);
  let total = 2 * s.padY + 4;

  const title = element.title?.trim() ?? "";
  const author = element.author?.trim() ?? "";
  if (title || author) {
    const titleH = title
      ? countLines(title, innerW, s.titleFontSize, BOLD_RATIO) * s.titleFontSize * s.titleLineHeight
      : 0;
    const authorH = author
      ? countLines(`— ${author}`, innerW, s.authorFontSize) * s.authorFontSize * s.authorLineHeight
      : 0;
    const headerH =
      title && author
        ? Math.max(titleH, authorH) + (title.length + author.length > 48 ? authorH : 0)
        : titleH + authorH;
    total += headerH + s.headerPadBottom + 2 + s.sectionGap;
  }

  const hasNotes = element.notes.length > 0;
  const twoCol = hasNotes && width >= s.twoColMinWidth;
  const totalRatio = s.leftColRatio + s.rightColRatio;
  const excerptW = twoCol
    ? Math.max(160, ((innerW - s.colGap) * s.leftColRatio) / totalRatio)
    : innerW;
  const notesW = twoCol
    ? Math.max(140, ((innerW - s.colGap) * s.rightColRatio) / totalRatio)
    : innerW;

  let excerptH = 0;
  const lineExtraForBadges = hasNotes ? 0.94 : 1;
  const effectiveExcerptW = Math.max(120, excerptW * lineExtraForBadges);
  element.lines.forEach((line, idx) => {
    if (idx > 0) excerptH += s.lineGap;
    if (!line.trim()) {
      excerptH += s.stanzaGap;
    } else {
      excerptH +=
        countLines(line, effectiveExcerptW, s.lineFontSize) * s.lineFontSize * s.lineLineHeight;
    }
  });

  if (!hasNotes) {
    return total + excerptH;
  }

  const noteTextW = Math.max(100, notesW - 2 * s.notePadX - s.noteNumSize - s.noteNumGap - 2);
  let notesH = 0;
  element.notes.forEach((note, idx) => {
    if (idx > 0) notesH += s.noteGap;
    const combined = note.target.trim()
      ? `${note.target.trim()}: ${note.text.trim()}`
      : note.text.trim();
    const textH =
      countLines(combined || " ", noteTextW, s.noteFontSize) * s.noteFontSize * s.noteLineHeight;
    notesH += 2 * s.notePadY + 4 + Math.max(s.noteNumSize, textH);
  });

  if (twoCol) {
    total += Math.max(excerptH, notesH);
  } else {
    total += excerptH + s.sectionGap + notesH;
  }

  return total;
}
