import type {
  FormulaLegendElement,
  PitfallAlertElement,
  SlideElement,
  SlideElementType,
  StepDerivationElement,
  TheoremBoxElement,
} from "../../types/elements";
import type { SlideLayout, SlideSpec } from "../../types/slide";
import {
  BOLD_RATIO,
  KATEX_SCALE,
  MONO_RATIO,
  TEXT_RATIO,
  countLines,
  fitFormulaSize,
  formulaHeight,
  keepWiderPart,
  rowWidth,
  sum,
} from "../text-metrics.ts";
import { splitInlineMath } from "./inline-math.ts";
import { NARROW_COLUMN_WIDTH, csElementFontSizes, csElementHeight } from "./cs-fit.ts";
import { humanitiesElementFontSizes, humanitiesElementHeight } from "./humanities-fit.ts";

/** Bố cục không vẽ khối chuyên môn; phải khớp với `visible_elements` ở `apps/api/app/media/slide_spec.py`. */
const HIDDEN_ELEMENT_LAYOUTS = new Set<SlideLayout>(["title", "two_column", "visual_focus"]);

/** Các loại khối đã có bản vẽ; phải khớp với `visible_elements` ở `apps/api/app/media/slide_spec.py`. */
const DRAWN_ELEMENT_TYPES = new Set<SlideElementType>([
  "theorem_box",
  "formula_legend",
  "step_derivation",
  "pitfall_alert",
  "code_spotlight",
  "io_trace",
  "flow_diagram",
  "complexity_chips",
  "stat_cards",
  "timeline_strip",
  "cause_effect_matrix",
  "source_quote",
]);

/** Trả các khối thật sự được vẽ trên slide; bố cục title, two_column, visual_focus trả mảng rỗng. */
export function shownElements(slide: Pick<SlideSpec, "layout" | "elements">): SlideElement[] {
  if (HIDDEN_ELEMENT_LAYOUTS.has(slide.layout) || !slide.elements?.length) {
    return [];
  }
  return slide.elements.filter((el) => DRAWN_ELEMENT_TYPES.has(el.type));
}

/** Số đo cố định (theo khung 1920) dùng chung cho component và hàm ước chiều cao. Chỉ sửa ở đây. */
export const ELEMENT_SIZES = {
  /** Khoảng cách giữa các khối và giữa khối cuối với danh sách ý. */
  gap: 20,
  radius: 16,
  theorem: {
    padX: 28,
    padY: 18,
    borderLeft: 6,
    sectionGap: 10,
    badgeFontSize: 22,
    badgePadX: 12,
    badgePadY: 4,
    titleFontSize: 28,
    titleLineHeight: 1.32,
    labelFontSize: 22,
    textFontSize: 26,
    textLineHeight: 1.45,
    formulaMaxSize: 30,
    formulaPadX: 20,
    formulaPadY: 10,
  },
  formulaLegend: {
    padX: 28,
    padY: 18,
    sectionGap: 14,
    formulaMaxSize: 32,
    formulaPadX: 20,
    formulaPadY: 12,
    captionFontSize: 23,
    captionLineHeight: 1.38,
    gridGap: 14,
    cardPadX: 16,
    cardPadY: 12,
    cardGap: 8,
    symbolFontSize: 26,
    meaningFontSize: 24,
    meaningLineHeight: 1.38,
    unitFontSize: 22,
  },
  stepDerivation: {
    padX: 28,
    padY: 18,
    titleFontSize: 27,
    titleLineHeight: 1.32,
    titleMarginBottom: 12,
    noteFontSize: 22,
    noteLineHeight: 1.35,
    noteGap: 6,
    stepPadX: 18,
    stepPadY: 10,
    stepGap: 10,
    labelFontSize: 22,
    labelMinWidth: 128,
    labelGap: 16,
    exprFontSize: 26,
    exprLineHeight: 1.42,
    exprFormulaMaxSize: 28,
  },
  pitfall: {
    padX: 28,
    padY: 18,
    borderLeft: 6,
    titleFontSize: 27,
    titleLineHeight: 1.32,
    sectionGap: 12,
    rowGap: 10,
    labelFontSize: 22,
    textFontSize: 26,
    textLineHeight: 1.45,
    boxPadX: 18,
    boxPadY: 12,
  },
} as const;

const TALL_INLINE_MATH = /\\([dt]?frac|int|sum|prod|lim)/;

/** Số cột của lưới thẻ giải nghĩa công thức, dùng chung cho vẽ và ước chiều cao. */
export function formulaLegendColumns(itemCount: number, width: number): number {
  if (itemCount <= 1) return 1;
  if (itemCount === 2 || itemCount === 4) return 2;
  return width < NARROW_COLUMN_WIDTH ? 2 : 3;
}

/** Bề rộng cột nhãn của bước biến đổi (khung 1920), dùng chung cho vẽ và ước cỡ. */
export function stepLabelWidth(labelText: string, innerWidth: number): number {
  const s = ELEMENT_SIZES.stepDerivation;
  const estimated = labelText.length * s.labelFontSize * BOLD_RATIO + 24;
  return Math.max(s.labelMinWidth, Math.min(innerWidth * 0.35, estimated));
}

/**
 * Ước chiều cao đoạn chữ có thể xen công thức `$...$`.
 * Bề ngang công thức tính bằng rowWidth; dòng có phân số/tích phân/tổng được tính cao hơn.
 */
export function inlineMathTextHeight(
  text: string,
  width: number,
  fontSize: number,
  lineHeight: number,
  ratio = TEXT_RATIO
): number {
  if (!text) return 0;
  const segments = splitInlineMath(text);
  const hasMath = segments.some((seg) => seg.math);
  if (!hasMath) {
    return countLines(text, width, fontSize, ratio) * fontSize * lineHeight;
  }

  const safeWidth = Math.max(fontSize, width);
  const charW = fontSize * ratio;
  let totalHeight = 0;
  let lineW = 0;
  let lineHasMath = false;
  let lineHasTall = false;

  const finishLine = () => {
    const mult = lineHasTall
      ? Math.max(lineHeight, 2.35)
      : lineHasMath
        ? Math.max(lineHeight, 1.55)
        : lineHeight;
    totalHeight += fontSize * mult;
    lineW = 0;
    lineHasMath = false;
    lineHasTall = false;
  };

  const addToken = (tokenW: number, isMath: boolean, isTall: boolean) => {
    if (lineW > 0 && lineW + tokenW > safeWidth) {
      finishLine();
    }
    if (tokenW > safeWidth) {
      const extraLines = Math.ceil(tokenW / safeWidth) - 1;
      lineHasMath = lineHasMath || isMath;
      lineHasTall = lineHasTall || isTall;
      for (let k = 0; k < extraLines; k += 1) {
        finishLine();
        lineHasMath = isMath;
        lineHasTall = isTall;
      }
      lineW = tokenW % safeWidth || safeWidth;
    } else {
      lineW += tokenW;
    }
    lineHasMath = lineHasMath || isMath;
    lineHasTall = lineHasTall || isTall;
  };

  for (const seg of segments) {
    if (seg.math) {
      const mathW = Math.max(1, rowWidth(keepWiderPart(seg.text))) * fontSize * KATEX_SCALE * 1.08;
      addToken(mathW, true, TALL_INLINE_MATH.test(seg.text));
      continue;
    }
    const paragraphs = seg.text.normalize("NFC").split("\n");
    for (let p = 0; p < paragraphs.length; p += 1) {
      if (p > 0) finishLine();
      const words = paragraphs[p].split(" ");
      for (let w = 0; w < words.length; w += 1) {
        if (w > 0 && lineW > 0) {
          lineW += charW;
        }
        const word = words[w];
        if (!word) continue;
        addToken(word.length * charW, false, false);
      }
    }
  }

  finishLine();
  return totalHeight;
}

function theoremBoxHeight(el: TheoremBoxElement, width: number, scale: number): number {
  const s = ELEMENT_SIZES.theorem;
  const innerWidth = width - (2 * s.padX + s.borderLeft) * scale - 2;
  const gap = s.sectionGap * scale;

  const badgeH = (s.badgeFontSize * 1.4 + 2 * s.badgePadY) * scale + 4;
  const titleSize = s.titleFontSize * scale;
  const titleH = countLines(el.title, innerWidth, titleSize, BOLD_RATIO) * titleSize * s.titleLineHeight;

  const textSize = s.textFontSize * scale;
  const hasHypothesis = Boolean(el.hypothesis?.trim());
  const parts: number[] = [badgeH, titleH];

  if (hasHypothesis) {
    const hypH = inlineMathTextHeight(
      `Giả thiết:   ${el.hypothesis}`,
      innerWidth,
      textSize,
      s.textLineHeight
    );
    const conH = inlineMathTextHeight(
      `Kết luận:   ${el.conclusion}`,
      innerWidth,
      textSize,
      s.textLineHeight
    );
    parts.push(hypH, conH);
  } else {
    parts.push(inlineMathTextHeight(el.conclusion, innerWidth, textSize, s.textLineHeight));
  }

  if (el.formula_latex?.trim()) {
    const formulaInner = Math.max(120, innerWidth - 2 * s.formulaPadX * scale - 2);
    const fSize = fitFormulaSize(el.formula_latex, formulaInner / scale, s.formulaMaxSize) * scale;
    parts.push(formulaHeight(el.formula_latex, fSize, 2 * s.formulaPadY * scale + 3));
  }

  return 2 * s.padY * scale + 3 + sum(parts) + gap * (parts.length - 1);
}

function formulaLegendHeight(el: FormulaLegendElement, width: number, scale: number): number {
  const s = ELEMENT_SIZES.formulaLegend;
  const innerWidth = width - 2 * s.padX * scale - 2;
  const gap = s.sectionGap * scale;

  const formulaInner = Math.max(120, innerWidth - 2 * s.formulaPadX * scale - 2);
  const fSize = fitFormulaSize(el.formula_latex, formulaInner / scale, s.formulaMaxSize) * scale;
  const parts: number[] = [formulaHeight(el.formula_latex, fSize, 2 * s.formulaPadY * scale + 3)];

  if (el.caption?.trim()) {
    const capSize = s.captionFontSize * scale;
    parts.push(countLines(el.caption, innerWidth, capSize) * capSize * s.captionLineHeight);
  }

  if (el.items.length > 0) {
    const cols = formulaLegendColumns(el.items.length, width);
    const gridGap = s.gridGap * scale;
    const cardWidth = (innerWidth - gridGap * (cols - 1)) / cols;
    const cardInner = Math.max(80, cardWidth - 2 * s.cardPadX * scale - 2);
    const meaningSize = s.meaningFontSize * scale;
    const symSize = s.symbolFontSize * scale;
    const unitSize = s.unitFontSize * scale;

    const cardHeights = el.items.map((item) => {
      // Hàng đầu gồm ký hiệu (KaTeX inline) và đơn vị [unit] nếu có.
      const symW = Math.max(1, rowWidth(keepWiderPart(item.symbol))) * symSize * KATEX_SCALE * 1.1;
      const unitW = item.unit?.trim() ? (item.unit.trim().length + 2) * unitSize * MONO_RATIO + 12 * scale : 0;
      const symTall = TALL_INLINE_MATH.test(item.symbol) ? 2.35 : 1.65;
      const headerRows = symW + unitW > cardInner ? 2 : 1;
      const headerH = headerRows * symSize * symTall;
      const meaningH = inlineMathTextHeight(item.meaning, cardInner, meaningSize, s.meaningLineHeight);
      return 2 * s.cardPadY * scale + 3 + headerH + s.cardGap * scale + meaningH;
    });

    let gridH = 0;
    for (let start = 0; start < cardHeights.length; start += cols) {
      gridH += Math.max(...cardHeights.slice(start, start + cols));
      if (start > 0) gridH += gridGap;
    }
    parts.push(gridH);
  }

  return 2 * s.padY * scale + 3 + sum(parts) + gap * (parts.length - 1);
}

function stepDerivationHeight(el: StepDerivationElement, width: number, scale: number): number {
  const s = ELEMENT_SIZES.stepDerivation;
  const baseInnerWidth = width - 2 * s.padX - 2;
  const innerWidth = width - 2 * s.padX * scale - 2;
  let total = 2 * s.padY * scale + 3;

  if (el.title?.trim()) {
    const titleSize = s.titleFontSize * scale;
    total +=
      countLines(el.title, innerWidth, titleSize, BOLD_RATIO) * titleSize * s.titleLineHeight +
      s.titleMarginBottom * scale;
  }

  const labelSize = s.labelFontSize * scale;
  const noteSize = s.noteFontSize * scale;
  const exprSize = s.exprFontSize * scale;

  for (let i = 0; i < el.steps.length; i += 1) {
    const step = el.steps[i];
    if (i > 0) total += s.stepGap * scale;

    if (step.note?.trim()) {
      const noteW = Math.max(120, innerWidth - 36 * scale);
      total +=
        inlineMathTextHeight(step.note, noteW, noteSize, s.noteLineHeight) + s.noteGap * scale;
    } else if (i > 0) {
      total += noteSize * s.noteLineHeight + s.noteGap * scale;
    }

    const labelText = step.label?.trim() || `Bước ${i + 1}`;
    const labelW = stepLabelWidth(labelText, baseInnerWidth);
    const labelColW = labelW * scale;
    const exprBaseW = Math.max(120, baseInnerWidth - 2 * s.stepPadX - 2 - labelW - s.labelGap);
    const exprW = Math.max(120, innerWidth - 2 * s.stepPadX * scale - 2 - labelColW - s.labelGap * scale);

    let exprH: number;
    if (step.is_latex) {
      const fSize = fitFormulaSize(step.expression, exprBaseW, s.exprFormulaMaxSize) * scale;
      // Vẽ inline với \displaystyle nên bỏ 2em lề của chế độ display, chỉ chừa dư 0.35em cho dòng.
      exprH = formulaHeight(step.expression, fSize) - 1.65 * fSize * KATEX_SCALE;
    } else {
      exprH = inlineMathTextHeight(step.expression, exprW, exprSize, s.exprLineHeight);
    }
    const labelH = countLines(labelText, labelColW, labelSize, BOLD_RATIO) * labelSize * 1.35;
    total += 2 * s.stepPadY * scale + 3 + Math.max(exprH, labelH);
  }

  return total;
}

function pitfallAlertHeight(el: PitfallAlertElement, width: number, scale: number): number {
  const s = ELEMENT_SIZES.pitfall;
  const innerWidth = width - (2 * s.padX + s.borderLeft) * scale - 2;
  const titleSize = s.titleFontSize * scale;
  const titleH = countLines(el.title, innerWidth, titleSize, BOLD_RATIO) * titleSize * s.titleLineHeight;

  const boxInner = Math.max(120, innerWidth - 2 * s.boxPadX * scale - 2);
  const textSize = s.textFontSize * scale;
  const labelH = s.labelFontSize * 1.35 * scale;
  const mistakeH =
    2 * s.boxPadY * scale +
    3 +
    labelH +
    4 * scale +
    inlineMathTextHeight(el.mistake, boxInner, textSize, s.textLineHeight);
  const fixH =
    2 * s.boxPadY * scale +
    3 +
    labelH +
    4 * scale +
    inlineMathTextHeight(el.fix, boxInner, textSize, s.textLineHeight);

  return 2 * s.padY * scale + 3 + titleH + s.sectionGap * scale + mistakeH + s.rowGap * scale + fixH;
}

/** Ước tổng chiều cao của các khối chuyên môn ở tỉ lệ scale, tính dư để không tràn khung. */
export function elementsHeight(elements: SlideElement[], width: number, scale: number): number {
  if (elements.length === 0) return 0;
  const heights = elements.map((el) => {
    switch (el.type) {
      case "theorem_box":
        return theoremBoxHeight(el, width, scale);
      case "formula_legend":
        return formulaLegendHeight(el, width, scale);
      case "step_derivation":
        return stepDerivationHeight(el, width, scale);
      case "pitfall_alert":
        return pitfallAlertHeight(el, width, scale);
      case "code_spotlight":
      case "io_trace":
      case "flow_diagram":
      case "complexity_chips":
        return csElementHeight(el, width, scale);
      case "stat_cards":
      case "timeline_strip":
      case "cause_effect_matrix":
      case "source_quote":
        return humanitiesElementHeight(el, width, scale);
      default:
        return 0;
    }
  });
  return sum(heights) + ELEMENT_SIZES.gap * scale * (elements.length - 1);
}

export interface ElementFontSizes {
  text: number[];
  code: number[];
}

/** Cỡ chữ chính (trước khi thu) của từng khối, để fitSlide xét `tooDense`. Không gồm nhãn, đơn vị. */
export function elementTextSizes(elements: SlideElement[], width: number): ElementFontSizes {
  const text: number[] = [];
  const code: number[] = [];
  for (const el of elements) {
    switch (el.type) {
      case "theorem_box": {
        const s = ELEMENT_SIZES.theorem;
        text.push(s.textFontSize);
        if (el.formula_latex?.trim()) {
          const inner = Math.max(120, width - 2 * s.padX - s.borderLeft - 2 * s.formulaPadX);
          text.push(fitFormulaSize(el.formula_latex, inner, s.formulaMaxSize) * KATEX_SCALE);
        }
        break;
      }
      case "formula_legend": {
        const s = ELEMENT_SIZES.formulaLegend;
        const inner = Math.max(120, width - 2 * s.padX - 2 * s.formulaPadX);
        text.push(fitFormulaSize(el.formula_latex, inner, s.formulaMaxSize) * KATEX_SCALE);
        if (el.items.length > 0) {
          text.push(s.meaningFontSize);
        }
        break;
      }
      case "step_derivation": {
        const s = ELEMENT_SIZES.stepDerivation;
        const innerWidth = width - 2 * s.padX - 2;
        for (let i = 0; i < el.steps.length; i += 1) {
          const step = el.steps[i];
          if (step.is_latex) {
            const labelText = step.label?.trim() || `Bước ${i + 1}`;
            const labelW = stepLabelWidth(labelText, innerWidth);
            const exprInner = Math.max(
              120,
              innerWidth - 2 * s.stepPadX - 2 - labelW - s.labelGap
            );
            text.push(fitFormulaSize(step.expression, exprInner, s.exprFormulaMaxSize) * KATEX_SCALE);
          } else {
            text.push(s.exprFontSize);
          }
        }
        break;
      }
      case "pitfall_alert": {
        const s = ELEMENT_SIZES.pitfall;
        text.push(s.textFontSize);
        break;
      }
      case "code_spotlight":
      case "io_trace":
      case "flow_diagram":
      case "complexity_chips": {
        const sizes = csElementFontSizes(el);
        text.push(...sizes.text);
        code.push(...sizes.code);
        break;
      }
      case "stat_cards":
      case "timeline_strip":
      case "cause_effect_matrix":
      case "source_quote": {
        const sizes = humanitiesElementFontSizes(el);
        text.push(...sizes.text);
        code.push(...sizes.code);
        break;
      }
    }
  }
  return { text, code };
}
