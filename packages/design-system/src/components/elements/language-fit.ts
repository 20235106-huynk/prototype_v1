import type {
  DialogueBubblesElement,
  DialogueTurn,
  ErrorCorrectionPairElement,
  GrammarPatternElement,
  GrammarSlot,
  VocabCardElement,
} from "../../types/elements";
import { BOLD_RATIO, TEXT_RATIO, countLines, sum } from "../text-metrics.ts";
import { NARROW_COLUMN_WIDTH } from "./cs-fit.ts";

/** Số đo cố định (theo khung 1920) dùng chung cho LanguageElements và hàm ước chiều cao. Chỉ sửa ở đây. */
export const LANGUAGE_SIZES = {
  radius: 16,
  vocabCard: {
    gridGap: 16,
    cardPadX: 22,
    cardPadY: 16,
    accentBorder: 5,
    innerGap: 8,
    headerGap: 10,
    termFontSize: 27,
    termLineHeight: 1.3,
    posFontSize: 19,
    posPadX: 10,
    posPadY: 2,
    ipaFontSize: 21,
    ipaLineHeight: 1.32,
    meaningFontSize: 23,
    meaningLineHeight: 1.38,
    exampleFontSize: 21,
    exampleLineHeight: 1.4,
    examplePadTop: 8,
  },
  grammarPattern: {
    padX: 26,
    padY: 20,
    sectionGap: 14,
    titleFontSize: 26,
    titleLineHeight: 1.32,
    slotGap: 10,
    slotRowGap: 12,
    slotPadX: 16,
    slotPadY: 10,
    slotTextFontSize: 24,
    slotTextLineHeight: 1.32,
    roleFontSize: 18,
    roleLineHeight: 1.3,
    roleGap: 4,
    plusFontSize: 24,
    plusWidth: 26,
    examplePadX: 18,
    examplePadY: 12,
    exampleFontSize: 23,
    exampleLineHeight: 1.4,
    noteFontSize: 21,
    noteLineHeight: 1.38,
  },
  dialogue: {
    padX: 26,
    padY: 20,
    sectionGap: 14,
    contextFontSize: 21,
    contextLineHeight: 1.38,
    contextPadBottom: 10,
    turnGap: 12,
    avatarSize: 44,
    avatarFontSize: 21,
    avatarGap: 14,
    bubbleMaxRatio: 0.82,
    bubblePadX: 20,
    bubblePadY: 12,
    bubbleBorder: 4,
    bubbleInnerGap: 4,
    speakerFontSize: 20,
    speakerLineHeight: 1.3,
    textFontSize: 23,
    textLineHeight: 1.4,
    transFontSize: 20,
    transLineHeight: 1.38,
  },
  errorCorrection: {
    padX: 26,
    padY: 20,
    sectionGap: 14,
    titleFontSize: 26,
    titleLineHeight: 1.32,
    pairGap: 14,
    pairPadX: 20,
    pairPadY: 14,
    rowGap: 8,
    markerWidth: 26,
    markerGap: 10,
    sentenceFontSize: 24,
    sentenceLineHeight: 1.42,
    explPadTop: 8,
    explFontSize: 21,
    explLineHeight: 1.38,
  },
} as const;

export type LanguageElement =
  | VocabCardElement
  | GrammarPatternElement
  | DialogueBubblesElement
  | ErrorCorrectionPairElement;

/** Số cột của lưới thẻ từ vựng: từ hai từ trở lên thì hai cột, cột hẹp thì một cột. */
export function vocabCardColumns(itemCount: number, width: number): number {
  return itemCount >= 2 && width >= NARROW_COLUMN_WIDTH ? 2 : 1;
}

/** Tách câu ví dụ theo từ khóa (không phân biệt hoa thường, so chuỗi thuần không dựng regex). */
export function splitVocabExample(
  example: string,
  term: string
): Array<{ text: string; match: boolean }> {
  const needle = term.trim();
  if (!needle) return [{ text: example, match: false }];

  const lowerExample = example.toLowerCase();
  const lowerNeedle = needle.toLowerCase();
  // Phòng trường hợp ký tự hiếm đổi độ dài khi chuyển chữ thường.
  if (lowerExample.length !== example.length || lowerNeedle.length !== needle.length) {
    return [{ text: example, match: false }];
  }

  const parts: Array<{ text: string; match: boolean }> = [];
  let cursor = 0;
  while (cursor < example.length) {
    const idx = lowerExample.indexOf(lowerNeedle, cursor);
    if (idx < 0) {
      parts.push({ text: example.slice(cursor), match: false });
      break;
    }
    if (idx > cursor) {
      parts.push({ text: example.slice(cursor, idx), match: false });
    }
    parts.push({ text: example.slice(idx, idx + needle.length), match: true });
    cursor = idx + needle.length;
  }
  return parts;
}

/** Ô chỉ gồm dấu câu (không có chữ hay số) thì không đặt dấu "+" ở cạnh. */
export function isPunctuationSlot(text: string): boolean {
  const trimmed = text.trim();
  return trimmed.length > 0 && !/[\p{L}\p{N}]/u.test(trimmed);
}

/** Có đặt dấu "+" giữa hai ô ngữ pháp kề nhau hay không. */
export function shouldShowPlusBetween(prev: GrammarSlot, next: GrammarSlot): boolean {
  return !isPunctuationSlot(prev.text) && !isPunctuationSlot(next.text);
}

/** Xếp bên trái/phải cho từng lượt hội thoại: giữ side nếu có, không thì xen kẽ theo người nói. */
export function resolveDialogueSides(turns: DialogueTurn[]): Array<"left" | "right"> {
  const speakerSide = new Map<string, "left" | "right">();
  let assignedCount = 0;

  return turns.map((turn) => {
    if (turn.side === "left" || turn.side === "right") {
      return turn.side;
    }
    const key = turn.speaker.trim().toLowerCase();
    const existing = speakerSide.get(key);
    if (existing) return existing;
    const side: "left" | "right" = assignedCount % 2 === 0 ? "left" : "right";
    assignedCount += 1;
    speakerSide.set(key, side);
    return side;
  });
}

export interface ErrorPairDiff {
  prefix: string;
  incorrectDiff: string;
  correctDiff: string;
  suffix: string;
}

/** So hai câu theo từ, bỏ phần đầu và phần cuối giống nhau để chỉ gạch/in đậm chỗ khác. */
export function diffErrorPair(incorrect: string, correct: string): ErrorPairDiff {
  const incWords = incorrect.trim().split(/\s+/).filter(Boolean);
  const corWords = correct.trim().split(/\s+/).filter(Boolean);

  let prefixLen = 0;
  const minLen = Math.min(incWords.length, corWords.length);
  while (prefixLen < minLen && incWords[prefixLen] === corWords[prefixLen]) {
    prefixLen += 1;
  }

  let suffixLen = 0;
  const maxSuffix = minLen - prefixLen;
  while (
    suffixLen < maxSuffix &&
    incWords[incWords.length - 1 - suffixLen] === corWords[corWords.length - 1 - suffixLen]
  ) {
    suffixLen += 1;
  }

  return {
    prefix: incWords.slice(0, prefixLen).join(" "),
    incorrectDiff: incWords.slice(prefixLen, incWords.length - suffixLen).join(" "),
    correctDiff: corWords.slice(prefixLen, corWords.length - suffixLen).join(" "),
    suffix: suffixLen > 0 ? incWords.slice(incWords.length - suffixLen).join(" ") : "",
  };
}

function vocabCardHeight(el: VocabCardElement, width: number, scale: number): number {
  const s = LANGUAGE_SIZES.vocabCard;
  if (el.items.length === 0) return 0;

  const cols = vocabCardColumns(el.items.length, width);
  const gap = s.gridGap * scale;
  const cardW = (width - gap * (cols - 1)) / cols;
  const innerW = Math.max(100, cardW - (2 * s.cardPadX + s.accentBorder) * scale - 2);

  const termSize = s.termFontSize * scale;
  const posSize = s.posFontSize * scale;
  const ipaSize = s.ipaFontSize * scale;
  const meaningSize = s.meaningFontSize * scale;
  const exampleSize = s.exampleFontSize * scale;

  const cardHeights = el.items.map((item) => {
    const termW = item.term.normalize("NFC").length * termSize * BOLD_RATIO;
    const posW = item.part_of_speech?.trim()
      ? item.part_of_speech.trim().normalize("NFC").length * posSize * BOLD_RATIO +
        (2 * s.posPadX + s.headerGap + 4) * scale
      : 0;
    const ipaW = item.ipa?.trim()
      ? item.ipa.trim().normalize("NFC").length * ipaSize * TEXT_RATIO + s.headerGap * scale
      : 0;

    let headerH: number;
    if (termW + posW + ipaW <= innerW * 0.92) {
      headerH = termSize * s.termLineHeight;
    } else {
      const termH = countLines(item.term, innerW, termSize, BOLD_RATIO) * termSize * s.termLineHeight;
      const metaText = [item.part_of_speech?.trim(), item.ipa?.trim()].filter(Boolean).join("   ");
      const metaH = metaText
        ? countLines(metaText, innerW, ipaSize, BOLD_RATIO) * ipaSize * s.ipaLineHeight + 4 * scale
        : 0;
      headerH = termH + metaH;
    }

    const parts: number[] = [
      headerH,
      countLines(item.meaning, innerW, meaningSize) * meaningSize * s.meaningLineHeight,
    ];
    if (item.example?.trim()) {
      parts.push(
        (s.examplePadTop + 2) * scale +
          countLines(item.example, innerW, exampleSize, BOLD_RATIO) *
            exampleSize *
            s.exampleLineHeight
      );
    }

    return 2 * s.cardPadY * scale + 4 + sum(parts) + s.innerGap * scale * (parts.length - 1);
  });

  let total = 0;
  for (let start = 0; start < cardHeights.length; start += cols) {
    total += Math.max(...cardHeights.slice(start, start + cols));
    if (start > 0) total += gap;
  }
  return total;
}

function grammarPatternHeight(el: GrammarPatternElement, width: number, scale: number): number {
  const s = LANGUAGE_SIZES.grammarPattern;
  const innerW = Math.max(120, width - 2 * s.padX * scale - 2);
  const parts: number[] = [];

  if (el.title?.trim()) {
    const titleSize = s.titleFontSize * scale;
    parts.push(countLines(el.title, innerW, titleSize, BOLD_RATIO) * titleSize * s.titleLineHeight);
  }

  if (el.slots.length > 0) {
    const slotSize = s.slotTextFontSize * scale;
    const roleSize = s.roleFontSize * scale;
    const slotGap = s.slotGap * scale;
    const plusW = s.plusWidth * scale;

    let slotsTotalH = 0;
    let lineW = 0;
    let lineH = 0;

    for (let i = 0; i < el.slots.length; i += 1) {
      const slot = el.slots[i];
      const hasPlus = i > 0 && shouldShowPlusBetween(el.slots[i - 1], slot);
      const textNaturalW =
        slot.text.normalize("NFC").length * slotSize * BOLD_RATIO + 2 * s.slotPadX * scale + 8;
      const roleNaturalW = slot.role?.trim()
        ? slot.role.trim().normalize("NFC").length * roleSize * TEXT_RATIO + 8
        : 0;
      const slotW = Math.min(innerW, Math.max(textNaturalW, roleNaturalW));
      const slotInnerW = Math.max(40, slotW - 2 * s.slotPadX * scale - 4);
      const pillH =
        2 * s.slotPadY * scale +
        6 +
        countLines(slot.text, slotInnerW, slotSize, BOLD_RATIO) * slotSize * s.slotTextLineHeight;
      const roleH = slot.role?.trim()
        ? s.roleGap * scale +
          countLines(slot.role, Math.max(40, slotW), roleSize) * roleSize * s.roleLineHeight
        : 0;
      const itemH = pillH + roleH;

      const addedW = (lineW > 0 ? slotGap : 0) + (hasPlus ? plusW + slotGap : 0) + slotW;
      if (lineW > 0 && lineW + addedW > innerW) {
        slotsTotalH += lineH + s.slotRowGap * scale;
        lineW = (hasPlus ? plusW + slotGap : 0) + slotW;
        lineH = itemH;
      } else {
        lineW += addedW;
        lineH = Math.max(lineH, itemH);
      }
    }
    slotsTotalH += lineH;
    parts.push(slotsTotalH);
  }

  if (el.example?.trim()) {
    const exSize = s.exampleFontSize * scale;
    const exInnerW = Math.max(100, innerW - 2 * s.examplePadX * scale - 2);
    parts.push(
      2 * s.examplePadY * scale +
        4 +
        countLines(`Ví dụ: ${el.example}`, exInnerW, exSize) * exSize * s.exampleLineHeight
    );
  }

  if (el.note?.trim()) {
    const noteSize = s.noteFontSize * scale;
    parts.push(
      countLines(`Lưu ý: ${el.note}`, innerW, noteSize) * noteSize * s.noteLineHeight
    );
  }

  return 2 * s.padY * scale + 4 + sum(parts) + s.sectionGap * scale * Math.max(0, parts.length - 1);
}

function dialogueBubblesHeight(el: DialogueBubblesElement, width: number, scale: number): number {
  const s = LANGUAGE_SIZES.dialogue;
  const innerW = Math.max(120, width - 2 * s.padX * scale - 2);
  const parts: number[] = [];

  if (el.context?.trim()) {
    const ctxSize = s.contextFontSize * scale;
    parts.push(
      (s.contextPadBottom + 2) * scale +
        countLines(el.context, innerW, ctxSize) * ctxSize * s.contextLineHeight
    );
  }

  if (el.turns.length > 0) {
    const bubbleOuterW = Math.min(
      innerW - (s.avatarSize + s.avatarGap) * scale,
      innerW * s.bubbleMaxRatio
    );
    const bubbleInnerW = Math.max(
      100,
      bubbleOuterW - (2 * s.bubblePadX + s.bubbleBorder) * scale - 2
    );
    const speakerSize = s.speakerFontSize * scale;
    const textSize = s.textFontSize * scale;
    const transSize = s.transFontSize * scale;

    const turnHeights = el.turns.map((turn) => {
      const lines: number[] = [
        countLines(turn.speaker, bubbleInnerW, speakerSize, BOLD_RATIO) *
          speakerSize *
          s.speakerLineHeight,
        countLines(turn.text, bubbleInnerW, textSize) * textSize * s.textLineHeight,
      ];
      if (turn.translation?.trim()) {
        lines.push(
          countLines(turn.translation, bubbleInnerW, transSize) * transSize * s.transLineHeight
        );
      }
      const bubbleH =
        2 * s.bubblePadY * scale +
        4 +
        sum(lines) +
        s.bubbleInnerGap * scale * (lines.length - 1);
      return Math.max(s.avatarSize * scale, bubbleH);
    });

    parts.push(sum(turnHeights) + s.turnGap * scale * (turnHeights.length - 1));
  }

  return 2 * s.padY * scale + 4 + sum(parts) + s.sectionGap * scale * Math.max(0, parts.length - 1);
}

function errorCorrectionPairHeight(
  el: ErrorCorrectionPairElement,
  width: number,
  scale: number
): number {
  const s = LANGUAGE_SIZES.errorCorrection;
  const innerW = Math.max(120, width - 2 * s.padX * scale - 2);
  const parts: number[] = [];

  if (el.title?.trim()) {
    const titleSize = s.titleFontSize * scale;
    parts.push(countLines(el.title, innerW, titleSize, BOLD_RATIO) * titleSize * s.titleLineHeight);
  }

  if (el.pairs.length > 0) {
    const pairInnerW = Math.max(100, innerW - 2 * s.pairPadX * scale - 2);
    const sentenceW = Math.max(80, pairInnerW - (s.markerWidth + s.markerGap) * scale);
    const sentenceSize = s.sentenceFontSize * scale;
    const explSize = s.explFontSize * scale;

    const pairHeights = el.pairs.map((pair) => {
      const rows: number[] = [
        countLines(pair.incorrect, sentenceW, sentenceSize, BOLD_RATIO) *
          sentenceSize *
          s.sentenceLineHeight,
        countLines(pair.correct, sentenceW, sentenceSize, BOLD_RATIO) *
          sentenceSize *
          s.sentenceLineHeight,
      ];
      if (pair.explanation?.trim()) {
        rows.push(
          (s.explPadTop + 2) * scale +
            countLines(pair.explanation, pairInnerW, explSize) * explSize * s.explLineHeight
        );
      }
      return 2 * s.pairPadY * scale + 4 + sum(rows) + s.rowGap * scale * (rows.length - 1);
    });

    parts.push(sum(pairHeights) + s.pairGap * scale * (pairHeights.length - 1));
  }

  return 2 * s.padY * scale + 4 + sum(parts) + s.sectionGap * scale * Math.max(0, parts.length - 1);
}

/** Ước chiều cao một khối nhóm Ngoại ngữ ở tỉ lệ scale, tính dư để không tràn khung. */
export function languageElementHeight(el: LanguageElement, width: number, scale: number): number {
  switch (el.type) {
    case "vocab_card":
      return vocabCardHeight(el, width, scale);
    case "grammar_pattern":
      return grammarPatternHeight(el, width, scale);
    case "dialogue_bubbles":
      return dialogueBubblesHeight(el, width, scale);
    case "error_correction_pair":
      return errorCorrectionPairHeight(el, width, scale);
  }
}

/** Cỡ chữ chính (trước khi thu) của một khối nhóm Ngoại ngữ. */
export function languageElementFontSizes(el: LanguageElement): {
  text: number[];
  code: number[];
} {
  switch (el.type) {
    case "vocab_card":
      return { text: [LANGUAGE_SIZES.vocabCard.meaningFontSize], code: [] };
    case "grammar_pattern":
      return { text: [LANGUAGE_SIZES.grammarPattern.slotTextFontSize], code: [] };
    case "dialogue_bubbles":
      return { text: [LANGUAGE_SIZES.dialogue.textFontSize], code: [] };
    case "error_correction_pair":
      return { text: [LANGUAGE_SIZES.errorCorrection.sentenceFontSize], code: [] };
  }
}
