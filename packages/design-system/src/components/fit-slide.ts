import type { SlideSpec } from "../types/slide";

/**
 * Tính cỡ chữ để nội dung nằm gọn trong khung 16:9. Chỉ dựa vào chữ, không đo DOM, nên web và
 * video cho cùng kết quả và khung hình không nhấp nháy. Mọi số đo theo khung gốc 1920x1080.
 */

export interface SlideFitOptions {
  deckTitle: string;
  showCitations: boolean;
  showImagePlaceholder: boolean;
  hasSubtitleBar: boolean;
}

export interface SlideFit {
  titleSize: number;
  /** Hệ số thu nhỏ của vùng nội dung, nhân vào mọi cỡ chữ, lề và khoảng cách trong đó. */
  bodyScale: number;
  bullet: { fontSize: number; lineHeight: number; gap: number };
  code: { fontSize: number; lineHeight: number };
  formulaSize: number;
  imageMaxHeight: number;
  /** Chữ phải nhỏ hơn ngưỡng đọc được từ cuối lớp thì mới vừa khung. */
  tooDense: boolean;
}

/** Đáy khung dành riêng cho phụ đề video (đủ hai dòng). */
export const SUBTITLE_ZONE = 120;

/** Dưới mức này (ý 29px còn khoảng 22px trên khung 1920) thì cuối lớp khó đọc. */
const MIN_READABLE_SCALE = 0.75;

/** Bề ngang trung bình của một ký tự so với cỡ chữ, ước hơi rộng để chừa dư cho phông thay thế. */
const TEXT_RATIO = 0.56;
const BOLD_RATIO = 0.62;
const MONO_RATIO = 0.61;

const CONTENT_WIDTH = 1760;
const COLUMN_GAP = 42;

/** Số dòng khi ngắt theo từ; từ dài hơn một dòng thì bị cắt sang dòng sau. */
function countLines(text: string, width: number, fontSize: number, ratio = TEXT_RATIO): number {
  const perLine = Math.max(1, Math.floor(width / (fontSize * ratio)));
  let lines = 0;
  for (const paragraph of text.split("\n")) {
    let used = 0;
    lines += 1;
    for (const word of paragraph.split(" ")) {
      const next = used === 0 ? word.length : used + 1 + word.length;
      if (next <= perLine) {
        used = next;
        continue;
      }
      if (used > 0) lines += 1;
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
  const title = countLines(slide.title, CONTENT_WIDTH, titleSize, BOLD_RATIO) * titleSize * 1.18;
  const subtitle = slide.subtitle
    ? 12 + countLines(slide.subtitle, CONTENT_WIDTH, 25) * 35
    : 0;
  const callout = slide.callout
    ? 48 + countLines(slide.callout, CONTENT_WIDTH - 53, 23) * 31
    : 0;
  const citations =
    options.showCitations && slide.source_citations?.length
      ? ` · Nguồn: ${slide.source_citations.join(", ")}`
      : "";
  const footer = 15 + countLines(options.deckTitle + citations, CONTENT_WIDTH - 180, 19) * 26;
  const paddingTop = 60;
  const paddingBottom = options.hasSubtitleBar ? SUBTITLE_ZONE : 48;
  const bodyMargins = 48;
  return (
    1080 - paddingTop - paddingBottom - badgeRow - title - subtitle - callout - footer - bodyMargins
  );
}

/** Chiều cao một danh sách ý có dấu đầu dòng, ở cỡ chữ đã thu nhỏ. */
function listHeight(
  items: string[],
  width: number,
  bullet: SlideFit["bullet"],
  scale: number,
  itemPadding = 0
): number {
  if (items.length === 0) return 0;
  const size = bullet.fontSize * scale;
  const heights = items.map(
    (item) =>
      countLines(item, width - 40 * scale, size) * size * bullet.lineHeight + itemPadding * scale
  );
  return sum(heights) + bullet.gap * scale * (items.length - 1);
}

/** Bề ngang công thức tính theo số ký hiệu nhìn thấy, bỏ tên lệnh và dấu ngoặc LaTeX. */
function fitFormulaSize(latex: string, width: number): number {
  const rows = latex.split("\\\\");
  const glyphs = (row: string) =>
    row.replace(/\\(frac|left|right|text|mathrm)/g, "").replace(/\\[a-zA-Z]+/g, "x")
      .replace(/[{}^_&\s]/g, "").length;
  const longest = Math.max(1, ...rows.map(glyphs));
  // 0.75: ký hiệu kèm khoảng trống quanh dấu phép tính; 1.21 là cỡ KaTeX nhân thêm.
  return Math.min(34, width / (longest * 0.75 * 1.21));
}

function formulaHeight(latex: string, size: number): number {
  const tall = /\\(frac|dfrac|int|sum|prod|lim|sqrt|begin)/.test(latex);
  const rows = latex.split("\\\\").length;
  const katexSize = size * 1.21;
  // Khung đệm 48, lề dưới 24, KaTeX chừa 1em trên và dưới.
  return 48 + 24 + katexSize * 2 + rows * katexSize * (tall ? 2.6 : 1.4);
}

function codeHeight(code: string, width: number, style: SlideFit["code"], scale: number): number {
  const size = style.fontSize * scale;
  const lines = countLines(code.replace(/\n+$/, ""), width - 48 * scale, size, MONO_RATIO);
  const languageBar = 36 * scale;
  return languageBar + 48 * scale + 24 * scale + lines * size * style.lineHeight;
}

/** Chiều cao thẻ ở bố cục visual_focus: có hình thì thẻ nhỏ, không hình thì thẻ là nội dung chính. */
function cardsHeight(cards: string[], hasImageSlot: boolean, scale: number): number {
  if (cards.length === 0) return 0;
  const columns = cards.length === 4 ? 2 : Math.min(3, cards.length);
  const size = (hasImageSlot ? 22 : 29) * scale;
  const padX = (hasImageSlot ? 22 : 32) * scale;
  const padY = (hasImageSlot ? 16 : 28) * scale;
  const gap = 20 * scale;
  const width = (CONTENT_WIDTH - gap * (columns - 1)) / columns - 2 * padX - 40 * scale;
  const heights = cards.map((card) => countLines(card, width, size) * size * 1.45 + 2 * padY);
  let total = 0;
  for (let start = 0; start < cards.length; start += columns) {
    const row = Math.max(...heights.slice(start, start + columns));
    total += Math.max(row, hasImageSlot ? 0 : 200 * scale);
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

  const textWidth = withImage ? (CONTENT_WIDTH - COLUMN_GAP) / 1.88 : CONTENT_WIDTH;
  const formulaSize = slide.formula_latex
    ? fitFormulaSize(slide.formula_latex, textWidth - 70)
    : 34;

  const heightAt = (scale: number): number => {
    if (slide.layout === "title") return 0;
    if (slide.layout === "two_column") {
      const width = (CONTENT_WIDTH - COLUMN_GAP) / 2 - 72 * scale;
      const style = { fontSize: 27, lineHeight: 1.55, gap: 18 };
      const columns = [slide.left_column, slide.right_column];
      return Math.max(...columns.map((c) => listHeight(c ?? [], width, style, scale))) + 72 * scale;
    }
    if (slide.layout === "visual_focus") {
      const cards = withImage ? slide.bullets.slice(0, 3) : slide.bullets;
      // Có hình thì chừa cho hình ít nhất 260.
      return cardsHeight(cards, withImage, scale) + (withImage ? 260 + COLUMN_GAP : 0);
    }
    const formula = slide.formula_latex
      ? formulaHeight(slide.formula_latex, formulaSize * scale)
      : 0;
    const codeBox = slide.code_block ? codeHeight(slide.code_block, textWidth, code, scale) : 0;
    const itemPadding = slide.layout === "summary" ? 28 : 0;
    return formula + codeBox + listHeight(slide.bullets, textWidth, bullet, scale, itemPadding);
  };

  let bodyScale = 1;
  while (heightAt(bodyScale) > available && bodyScale > 0.3) {
    bodyScale = Math.round((bodyScale - 0.05) * 100) / 100;
  }

  let imageMaxHeight = Math.min(520, available);
  if (slide.layout === "visual_focus") {
    const cards = slide.bullets.slice(0, 3);
    imageMaxHeight = Math.min(460, available - cardsHeight(cards, true, bodyScale) - COLUMN_GAP);
  }

  return {
    titleSize,
    bodyScale,
    bullet,
    code,
    formulaSize,
    imageMaxHeight,
    tooDense: bodyScale < MIN_READABLE_SCALE,
  };
}
