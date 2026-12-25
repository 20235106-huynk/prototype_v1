import type { SlideSpec } from "../types/slide";

/**
 * Tính cỡ chữ để nội dung nằm gọn trong khung 16:9. Chỉ dựa vào chữ, không đo DOM, nên web và
 * video cho cùng kết quả và khung hình không nhấp nháy. Mọi số đo theo khung gốc 1920x1080.
 */

export interface SlideFitOptions {
  deckTitle: string;
  showCitations: boolean;
  showImagePlaceholder: boolean;
  /** Chừa đáy khung cho phụ đề, kể cả ở khung hình đang không có câu nào. */
  reserveSubtitleSpace: boolean;
}

interface ListStyle {
  fontSize: number;
  lineHeight: number;
  gap: number;
}

export interface SlideFit {
  titleSize: number;
  /** Hệ số thu nhỏ của vùng nội dung, nhân vào mọi cỡ chữ, lề và khoảng cách trong đó. */
  bodyScale: number;
  bullet: ListStyle;
  /** Danh sách trong mỗi cột của bố cục two_column. */
  column: ListStyle & { padding: number };
  /** Thẻ của bố cục visual_focus. */
  card: { fontSize: number; lineHeight: number; gap: number; padX: number; padY: number; minHeight: number };
  code: { fontSize: number; lineHeight: number };
  formulaSize: number;
  imageMaxHeight: number;
  /** Có chữ trong vùng nội dung phải nhỏ hơn ngưỡng đọc được từ cuối lớp thì mới vừa khung. */
  tooDense: boolean;
}

/** Đáy khung dành riêng cho phụ đề video (đủ hai dòng). */
export const SUBTITLE_ZONE = 120;

/** Số đo cố định mà SlideCanvas vẽ và fitSlide dùng để ước chiều cao. Chỉ sửa ở đây. */
export const SLIDE_SIZES = {
  page: { paddingTop: 60, paddingX: 80, paddingBottom: 48 },
  title: { lineHeight: 1.18 },
  subtitle: { fontSize: 25, lineHeight: 1.4, marginTop: 12 },
  callout: { fontSize: 23, padX: 24, padY: 15, border: 5, marginBottom: 18 },
  footer: { fontSize: 19, paddingTop: 14 },
  stage: { marginY: 24, columnGap: 42 },
  /** Khoảng cách dưới hộp công thức và hộp code. */
  blockGap: 24,
  formula: { padX: 32, padY: 24, border: 6 },
  code: { padding: 24, barFontSize: 16, barPadX: 20, barPadY: 8 },
  /** Khoảng giữa dấu đầu dòng và chữ; thẻ tóm tắt có thêm lề trong. */
  bullet: { markerGap: 14, summaryPadX: 22, summaryPadY: 14 },
  columnMarkerGap: 12,
  /** Hình đứng cạnh chữ rộng 0.88 phần cột chữ; các số còn lại là chiều cao hình. */
  image: { flex: 0.88, maxHeight: 520, maxHeightAboveCards: 460, minHeightAboveCards: 260 },
};

/** Cỡ chữ KaTeX tự nhân thêm (.katex { font-size: 1.21em } trong katex.css). */
const KATEX_SCALE = 1.21;

/** Cỡ chữ nhỏ nhất còn đọc được trên khung 1920: ý 29px thu còn 75%. */
const MIN_TEXT_SIZE = 21.75;
/** Ngưỡng riêng cho code: code dài 19px thu còn 75% (spec/04). */
const MIN_CODE_SIZE = 14;

/** Bề ngang trung bình của một ký tự so với cỡ chữ, ước hơi rộng để chừa dư cho phông thay thế. */
const TEXT_RATIO = 0.56;
const BOLD_RATIO = 0.62;
const MONO_RATIO = 0.61;

const CONTENT_WIDTH = 1920 - 2 * SLIDE_SIZES.page.paddingX;
const COLUMN_GAP = SLIDE_SIZES.stage.columnGap;

/** Số dòng khi ngắt theo từ; từ dài hơn một dòng thì bị cắt sang dòng sau. */
function countLines(text: string, width: number, fontSize: number, ratio = TEXT_RATIO): number {
  const perLine = Math.max(1, Math.floor(width / (fontSize * ratio)));
  let lines = 0;
  // NFC để chữ Việt gõ dạng tách dấu không bị đếm mỗi dấu là một ký tự.
  for (const paragraph of text.normalize("NFC").split("\n")) {
    // -1: dòng còn trống. 0 trở lên: đã có chữ hoặc dấu cách thụt đầu dòng.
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

const sum = (values: number[]) => values.reduce((total, value) => total + value, 0);

function fitTitleSize(slide: SlideSpec): number {
  const sizes = slide.layout === "title" ? [68, 52, 44] : [52, 44, 38];
  const fits = (size: number) => countLines(slide.title, CONTENT_WIDTH, size, BOLD_RATIO) <= 2;
  return sizes.find(fits) ?? sizes[sizes.length - 1];
}

/** Chiều cao còn lại cho vùng nội dung sau đầu trang, dòng ghi nhớ và chân trang. */
function bodyHeight(slide: SlideSpec, titleSize: number, options: SlideFitOptions): number {
  const badgeRow = 44;
  const { page, title: titleStyle, subtitle: sub, callout: box, footer: foot } = SLIDE_SIZES;
  const title =
    countLines(slide.title, CONTENT_WIDTH, titleSize, BOLD_RATIO) * titleSize * titleStyle.lineHeight;
  const subtitle = slide.subtitle
    ? sub.marginTop +
      countLines(slide.subtitle, CONTENT_WIDTH, sub.fontSize) * sub.fontSize * sub.lineHeight
    : 0;
  // 1.35: chiều cao dòng mặc định của phông, ước hơi rộng.
  const callout = slide.callout
    ? 2 * box.padY +
      box.marginBottom +
      countLines(slide.callout, CONTENT_WIDTH - 2 * box.padX - box.border, box.fontSize) *
        box.fontSize *
        1.35
    : 0;
  const citations =
    options.showCitations && slide.source_citations?.length
      ? ` · Nguồn: ${slide.source_citations.join(", ")}`
      : "";
  // 180: chỗ của số trang bên phải; 1px viền trên.
  const footer =
    1 +
    foot.paddingTop +
    countLines(options.deckTitle + citations, CONTENT_WIDTH - 180, foot.fontSize) *
      foot.fontSize *
      1.35;
  const paddingBottom = options.reserveSubtitleSpace ? SUBTITLE_ZONE : page.paddingBottom;
  const stageMargins = 2 * SLIDE_SIZES.stage.marginY;
  return (
    1080 - page.paddingTop - paddingBottom - badgeRow - title - subtitle - callout - footer - stageMargins
  );
}

/** Chiều cao một danh sách ý có dấu đầu dòng, ở cỡ chữ đã thu nhỏ. */
function listHeight(
  items: string[],
  width: number,
  style: ListStyle,
  scale: number,
  cardPadding = { x: 0, y: 0 }
): number {
  if (items.length === 0) return 0;
  const size = style.fontSize * scale;
  // 40: dấu đầu dòng và khoảng cách sau nó.
  const textWidth = width - (40 + 2 * cardPadding.x) * scale;
  const heights = items.map(
    (item) =>
      countLines(item, textWidth, size) * size * style.lineHeight + 2 * cardPadding.y * scale
  );
  return sum(heights) + style.gap * scale * (items.length - 1);
}

/** Vị trí ngay sau dấu } khớp với dấu { ở vị trí open. */
function groupEnd(latex: string, open: number): number {
  let depth = 0;
  for (let i = open; i < latex.length; i += 1) {
    if (latex[i] === "\\") i += 1;
    else if (latex[i] === "{") depth += 1;
    else if (latex[i] === "}" && --depth === 0) return i + 1;
  }
  return latex.length;
}

/** Phân số chỉ rộng bằng phần dài hơn của tử và mẫu: thay cả phân số bằng phần đó. */
function keepWiderPart(latex: string): string {
  const frac = /\\[dt]?frac\s*\{/.exec(latex);
  if (!frac) return latex;
  const open = frac.index + frac[0].length - 1;
  const numeratorEnd = groupEnd(latex, open);
  const denominatorOpen = latex.indexOf("{", numeratorEnd);
  if (denominatorOpen < 0) return latex;
  const denominatorEnd = groupEnd(latex, denominatorOpen);
  const numerator = keepWiderPart(latex.slice(open + 1, numeratorEnd - 1));
  const denominator = keepWiderPart(latex.slice(denominatorOpen + 1, denominatorEnd - 1));
  const wider = rowWidth(numerator) > rowWidth(denominator) ? numerator : denominator;
  return latex.slice(0, frac.index) + wider + keepWiderPart(latex.slice(denominatorEnd));
}

const OPERATORS =
  /[=+<>-]|\\(cdot|times|div|pm|mp|leq?|geq?|neq?|approx|equiv|mid|to|Rightarrow|Leftrightarrow|in|subset|cup|cap)(?![a-zA-Z])/g;

/** Bề ngang một dòng công thức, tính theo em, từ các ký hiệu nhìn thấy. */
function rowWidth(row: string): number {
  const glyphs = row
    .replace(/\\(begin|end)\{[^}]*\}/g, "")
    .replace(/\\(left|right|text|mathrm)(?![a-zA-Z])/g, "")
    .replace(/\\[,;:! ]/g, "")
    .replace(/\\q?quad/g, "xx")
    .replace(/\\(sin|cos|tan|cot|log|ln|lim|max|min)(?![a-zA-Z])/g, "$1")
    .replace(OPERATORS, "=")
    .replace(/\\[a-zA-Z]+/g, "x")
    .replace(/[{}^_&\s]/g, "");
  const operators = glyphs.split("=").length - 1;
  const brackets = glyphs.replace(/[^()[\]|]/g, "").length;
  // Dấu phép tính kèm khoảng trống hai bên rộng khoảng gấp đôi chữ, ngoặc thì hẹp.
  return operators * 1.2 + brackets * 0.39 + (glyphs.length - operators - brackets) * 0.62;
}

function fitFormulaSize(latex: string, width: number): number {
  const rows = keepWiderPart(latex).split("\\\\");
  const widest = Math.max(1, ...rows.map(rowWidth));
  return Math.min(34, width / (widest * KATEX_SCALE));
}

/** Chiều cao các dòng, tính theo em. Chỉ dòng có phân số, tích phân, tổng mới cao hơn. */
function stackedRowsHeight(latex: string): number {
  const rows = latex.trim().replace(/\\\\$/, "").split("\\\\");
  return sum(rows.map((row) => (/\\([dt]?frac|int|sum|prod|lim)/.test(row) ? 2.6 : 1.4)));
}

function formulaHeight(latex: string, size: number): number {
  // Các khối \begin…\end đứng cạnh nhau (ma trận) thì chỉ khối cao nhất quyết định chiều cao.
  let tallestBlock = 1.4;
  const outside = latex.replace(/\\begin\{([^}]+)\}([\s\S]*?)\\end\{\1\}/g, (_, _name, body) => {
    tallestBlock = Math.max(tallestBlock, stackedRowsHeight(body));
    return "x";
  });
  const em = stackedRowsHeight(outside) + tallestBlock - 1.4;
  const katexSize = size * KATEX_SCALE;
  // Lề trong và lề dưới của hộp, KaTeX chừa thêm 1em trên và dưới.
  const boxSpacing = 2 * SLIDE_SIZES.formula.padY + SLIDE_SIZES.blockGap;
  return boxSpacing + katexSize * 2 + em * katexSize;
}

function codeHeight(code: string, width: number, style: SlideFit["code"], scale: number): number {
  const size = style.fontSize * scale;
  const { padding } = SLIDE_SIZES.code;
  // Tab được vẽ rộng 4 dấu cách (tabSize của <pre>).
  const text = code.replace(/\t/g, "    ").replace(/\n+$/, "");
  const lines = countLines(text, width - 2 * padding * scale, size, MONO_RATIO);
  // Thanh ghi tên ngôn ngữ: chữ 16px và lề trên dưới 8px.
  const languageBar = 36 * scale;
  return languageBar + (2 * padding + SLIDE_SIZES.blockGap) * scale + lines * size * style.lineHeight;
}

/** Chiều cao thẻ ở bố cục visual_focus: có hình thì thẻ nhỏ, không hình thì thẻ là nội dung chính. */
function cardsHeight(cards: string[], style: SlideFit["card"], scale: number): number {
  if (cards.length === 0) return 0;
  const columns = cards.length === 4 ? 2 : Math.min(3, cards.length);
  const size = style.fontSize * scale;
  const gap = style.gap * scale;
  const width =
    (CONTENT_WIDTH - gap * (columns - 1)) / columns - (2 * style.padX + 40) * scale;
  const heights = cards.map(
    (card) => countLines(card, width, size) * size * style.lineHeight + 2 * style.padY * scale
  );
  let total = 0;
  for (let start = 0; start < cards.length; start += columns) {
    const row = Math.max(...heights.slice(start, start + columns));
    total += Math.max(row, style.minHeight * scale);
    if (start > 0) total += gap;
  }
  return total;
}

export function hasImageSlot(slide: SlideSpec, showImagePlaceholder: boolean): boolean {
  if (slide.image_url) return true;
  // Bố cục chữ thường chỉ chờ hình khi bài soạn có gợi ý hình.
  return (
    showImagePlaceholder &&
    (slide.layout === "visual_focus" ||
      slide.layout === "image_split" ||
      Boolean(slide.image_hint || slide.image_prompt))
  );
}

export function fitSlide(slide: SlideSpec, options: SlideFitOptions): SlideFit {
  const titleSize = fitTitleSize(slide);
  const available = bodyHeight(slide, titleSize, options);
  const withImage = hasImageSlot(slide, options.showImagePlaceholder);

  const denseList = slide.bullets.length >= 6;
  const bullet = denseList
    ? { fontSize: 26, lineHeight: 1.42, gap: 10 }
    : { fontSize: 29, lineHeight: 1.52, gap: 16 };
  const longCode = (slide.code_block?.trimEnd().split("\n").length ?? 0) > 10;
  const code = longCode ? { fontSize: 19, lineHeight: 1.35 } : { fontSize: 23, lineHeight: 1.48 };
  const column = { fontSize: 27, lineHeight: 1.55, gap: 18, padding: 36 };
  // Có hình thì thẻ nhỏ, không hình thì thẻ là nội dung chính.
  const card = withImage
    ? { fontSize: 22, lineHeight: 1.45, gap: 20, padX: 22, padY: 16, minHeight: 0 }
    : { fontSize: 29, lineHeight: 1.45, gap: 20, padX: 32, padY: 28, minHeight: 200 };

  const textWidth = withImage
    ? (CONTENT_WIDTH - COLUMN_GAP) / (1 + SLIDE_SIZES.image.flex)
    : CONTENT_WIDTH;
  const formulaInner = textWidth - 2 * SLIDE_SIZES.formula.padX - SLIDE_SIZES.formula.border;
  const formulaSize = slide.formula_latex
    ? fitFormulaSize(slide.formula_latex, formulaInner)
    : 34;

  const heightAt = (scale: number): number => {
    if (slide.layout === "title") return 0;
    if (slide.layout === "two_column") {
      const padding = 2 * column.padding * scale;
      const width = (CONTENT_WIDTH - COLUMN_GAP) / 2 - padding;
      const columns = [slide.left_column, slide.right_column];
      return Math.max(...columns.map((c) => listHeight(c ?? [], width, column, scale))) + padding;
    }
    if (slide.layout === "visual_focus") {
      const cards = withImage ? slide.bullets.slice(0, 3) : slide.bullets;
      const imageRoom = SLIDE_SIZES.image.minHeightAboveCards + COLUMN_GAP;
      return cardsHeight(cards, card, scale) + (withImage ? imageRoom : 0);
    }
    const formula = slide.formula_latex
      ? formulaHeight(slide.formula_latex, formulaSize * scale)
      : 0;
    const codeBox = slide.code_block ? codeHeight(slide.code_block, textWidth, code, scale) : 0;
    const { summaryPadX, summaryPadY } = SLIDE_SIZES.bullet;
    const cardPadding =
      slide.layout === "summary" ? { x: summaryPadX, y: summaryPadY } : undefined;
    return formula + codeBox + listHeight(slide.bullets, textWidth, bullet, scale, cardPadding);
  };

  let bodyScale = 1;
  while (heightAt(bodyScale) > available && bodyScale > 0.3) {
    bodyScale = Math.round((bodyScale - 0.05) * 100) / 100;
  }

  let imageMaxHeight = Math.min(SLIDE_SIZES.image.maxHeight, available);
  if (slide.layout === "visual_focus") {
    const cards = slide.bullets.slice(0, 3);
    imageMaxHeight = Math.min(
      SLIDE_SIZES.image.maxHeightAboveCards,
      available - cardsHeight(cards, card, bodyScale) - COLUMN_GAP
    );
  }

  // Cỡ chữ (trước khi thu) của những phần thật sự được vẽ trong vùng nội dung.
  const textSizes: number[] = [];
  let codeSize: number | undefined;
  if (slide.layout === "two_column") {
    if (slide.left_column?.length || slide.right_column?.length) textSizes.push(column.fontSize);
  } else if (slide.layout === "visual_focus") {
    if (slide.bullets.length) textSizes.push(card.fontSize);
  } else if (slide.layout !== "title") {
    if (slide.bullets.length) textSizes.push(bullet.fontSize);
    if (slide.formula_latex) textSizes.push(formulaSize * KATEX_SCALE);
    if (slide.code_block) codeSize = code.fontSize;
  }
  const tooDense =
    textSizes.some((size) => size * bodyScale < MIN_TEXT_SIZE) ||
    (codeSize !== undefined && codeSize * bodyScale < MIN_CODE_SIZE);

  return {
    titleSize,
    bodyScale,
    bullet,
    column,
    card,
    code,
    formulaSize,
    imageMaxHeight,
    tooDense,
  };
}
