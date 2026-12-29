import type {
  KeyTakeawaysElement,
  MiniQuizElement,
  ObjectiveListElement,
} from "../../types/elements";
import { BOLD_RATIO, countLines, sum } from "../text-metrics.ts";
import { NARROW_COLUMN_WIDTH } from "./cs-fit.ts";
import { inlineMathTextHeight } from "./inline-math-fit.ts";

/** Số đo cố định (theo khung 1920) dùng chung cho GeneralElements và hàm ước chiều cao. Chỉ sửa ở đây. */
export const GENERAL_SIZES = {
  radius: 16,
  objectiveList: {
    padX: 26,
    padY: 20,
    sectionGap: 14,
    titleFontSize: 26,
    titleLineHeight: 1.32,
    rowGap: 10,
    rowPadX: 18,
    rowPadY: 12,
    badgeWidth: 152,
    badgeGap: 14,
    badgeFontSize: 19,
    badgePadX: 12,
    badgePadY: 4,
    textFontSize: 24,
    textLineHeight: 1.42,
  },
  keyTakeaways: {
    padX: 26,
    padY: 20,
    sectionGap: 14,
    titleFontSize: 26,
    titleLineHeight: 1.32,
    rowGap: 10,
    rowPadX: 18,
    rowPadY: 12,
    markerWidth: 26,
    markerGap: 12,
    textFontSize: 24,
    textLineHeight: 1.42,
  },
  miniQuiz: {
    padX: 26,
    padY: 20,
    sectionGap: 14,
    questionFontSize: 25,
    questionLineHeight: 1.42,
    optionGap: 12,
    optionPadX: 16,
    optionPadY: 12,
    letterSize: 34,
    letterFontSize: 20,
    letterGap: 12,
    checkWidth: 26,
    optionFontSize: 23,
    optionLineHeight: 1.4,
    explPadX: 18,
    explPadY: 12,
    explFontSize: 22,
    explLineHeight: 1.4,
  },
} as const;

export type GeneralElement = ObjectiveListElement | KeyTakeawaysElement | MiniQuizElement;

export const QUIZ_OPTION_LETTERS = ["A", "B", "C", "D"] as const;

/** Nhãn chữ cái A–D cho đáp án thứ index. */
export function quizOptionLetter(index: number): string {
  return QUIZ_OPTION_LETTERS[index] ?? String.fromCharCode(65 + index);
}

/** Số cột của đáp án trắc nghiệm: cột rộng thì hai cột, cột hẹp thì một cột. */
export function miniQuizColumns(width: number): number {
  return width >= NARROW_COLUMN_WIDTH ? 2 : 1;
}

function objectiveListHeight(el: ObjectiveListElement, width: number, scale: number): number {
  const s = GENERAL_SIZES.objectiveList;
  const innerW = Math.max(120, width - 2 * s.padX * scale - 2);
  const title = el.title?.trim() || "Mục tiêu bài học";
  const titleSize = s.titleFontSize * scale;
  const titleH = countLines(title, innerW, titleSize, BOLD_RATIO) * titleSize * s.titleLineHeight;

  const textSize = s.textFontSize * scale;
  const badgeH = (s.badgeFontSize * 1.35 + 2 * s.badgePadY) * scale + 4;
  const rowHeights = el.items.map((item) => {
    const hasBadge = Boolean(item.bloom_level);
    const textW = Math.max(
      80,
      innerW - 2 * s.rowPadX * scale - 2 - (hasBadge ? (s.badgeWidth + s.badgeGap) * scale : 0)
    );
    const textH = inlineMathTextHeight(item.text, textW, textSize, s.textLineHeight);
    return 2 * s.rowPadY * scale + 4 + Math.max(hasBadge ? badgeH : 0, textH);
  });

  const listH =
    rowHeights.length > 0 ? sum(rowHeights) + s.rowGap * scale * (rowHeights.length - 1) : 0;
  return 2 * s.padY * scale + 4 + titleH + (listH ? s.sectionGap * scale + listH : 0);
}

function keyTakeawaysHeight(el: KeyTakeawaysElement, width: number, scale: number): number {
  const s = GENERAL_SIZES.keyTakeaways;
  const innerW = Math.max(120, width - 2 * s.padX * scale - 2);
  const title = el.title?.trim() || "Ghi nhớ";
  const titleSize = s.titleFontSize * scale;
  const titleH = countLines(title, innerW, titleSize, BOLD_RATIO) * titleSize * s.titleLineHeight;

  const textSize = s.textFontSize * scale;
  const textW = Math.max(80, innerW - (2 * s.rowPadX + s.markerWidth + s.markerGap) * scale - 2);
  const rowHeights = el.items.map(
    (item) =>
      2 * s.rowPadY * scale + 4 + inlineMathTextHeight(item, textW, textSize, s.textLineHeight)
  );

  const listH =
    rowHeights.length > 0 ? sum(rowHeights) + s.rowGap * scale * (rowHeights.length - 1) : 0;
  return 2 * s.padY * scale + 4 + titleH + (listH ? s.sectionGap * scale + listH : 0);
}

function miniQuizHeight(el: MiniQuizElement, width: number, scale: number): number {
  const s = GENERAL_SIZES.miniQuiz;
  const innerW = Math.max(120, width - 2 * s.padX * scale - 2);
  const qSize = s.questionFontSize * scale;
  const questionH = inlineMathTextHeight(el.question, innerW, qSize, s.questionLineHeight, BOLD_RATIO);

  const cols = miniQuizColumns(width);
  const gap = s.optionGap * scale;
  const optW = (innerW - gap * (cols - 1)) / cols;
  const optTextW = Math.max(
    80,
    optW - (2 * s.optionPadX + s.letterSize + s.letterGap + s.checkWidth + s.letterGap) * scale - 4
  );
  const optSize = s.optionFontSize * scale;

  const optHeights = el.options.map((opt) => {
    const textH = inlineMathTextHeight(opt, optTextW, optSize, s.optionLineHeight);
    return 2 * s.optionPadY * scale + 6 + Math.max(s.letterSize * scale, textH);
  });

  let optionsH = 0;
  for (let start = 0; start < optHeights.length; start += cols) {
    optionsH += Math.max(...optHeights.slice(start, start + cols));
    if (start > 0) optionsH += gap;
  }

  // Luôn tính chiều cao thẻ giải thích kể cả khi ẩn đáp án để bật/tắt không làm nhảy cỡ chữ.
  const letter = quizOptionLetter(el.correct_index);
  const explText = el.explanation?.trim()
    ? `Đáp án ${letter}: ${el.explanation.trim()}`
    : `Đáp án ${letter}`;
  const explInnerW = Math.max(100, innerW - 2 * s.explPadX * scale - 2);
  const explSize = s.explFontSize * scale;
  const explH =
    2 * s.explPadY * scale + 4 + inlineMathTextHeight(explText, explInnerW, explSize, s.explLineHeight);

  return 2 * s.padY * scale + 4 + questionH + s.sectionGap * scale + optionsH + s.sectionGap * scale + explH;
}

/** Ước chiều cao một khối sư phạm dùng chung ở tỉ lệ scale, tính dư để không tràn khung. */
export function generalElementHeight(el: GeneralElement, width: number, scale: number): number {
  switch (el.type) {
    case "objective_list":
      return objectiveListHeight(el, width, scale);
    case "key_takeaways":
      return keyTakeawaysHeight(el, width, scale);
    case "mini_quiz":
      return miniQuizHeight(el, width, scale);
  }
}

/** Cỡ chữ chính (trước khi thu) của một khối sư phạm dùng chung. */
export function generalElementFontSizes(el: GeneralElement): {
  text: number[];
  code: number[];
} {
  switch (el.type) {
    case "objective_list":
      return { text: [GENERAL_SIZES.objectiveList.textFontSize], code: [] };
    case "key_takeaways":
      return { text: [GENERAL_SIZES.keyTakeaways.textFontSize], code: [] };
    case "mini_quiz":
      return {
        text: [GENERAL_SIZES.miniQuiz.questionFontSize, GENERAL_SIZES.miniQuiz.optionFontSize],
        code: [],
      };
  }
}
