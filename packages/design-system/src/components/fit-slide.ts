import type { SlideSpec } from "../types/slide";
import {
  BOLD_RATIO,
  KATEX_SCALE,
  MONO_RATIO,
  countLines,
  fitFormulaSize,
  formulaHeight,
  sum,
} from "./text-metrics.ts";
import { inlineMathTextHeight } from "./elements/inline-math-fit.ts";
import {
  ELEMENT_SIZES,
  elementTextSizes,
  elementsHeight,
  shownElements,
} from "./elements/element-fit.ts";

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

/** Cỡ chữ nhỏ nhất còn đọc được trên khung 1920: ý 29px thu còn 75%. */
const MIN_TEXT_SIZE = 21.75;
/** Ngưỡng riêng cho code: code dài 19px thu còn 75% (spec/04). */
const MIN_CODE_SIZE = 14;

const CONTENT_WIDTH = 1920 - 2 * SLIDE_SIZES.page.paddingX;
const COLUMN_GAP = SLIDE_SIZES.stage.columnGap;

/** Bề rộng cột chữ theo khung chuẩn 1920 (đủ ngang hoặc chia cột khi có hình). */
export function textColumnWidth(withImage: boolean): number {
  return withImage
    ? (CONTENT_WIDTH - COLUMN_GAP) / (1 + SLIDE_SIZES.image.flex)
    : CONTENT_WIDTH;
}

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
      inlineMathTextHeight(slide.subtitle, CONTENT_WIDTH, sub.fontSize, sub.lineHeight)
    : 0;
  // 1.35: chiều cao dòng mặc định của phông, ước hơi rộng.
  const callout = slide.callout
    ? 2 * box.padY +
      box.marginBottom +
      inlineMathTextHeight(
        slide.callout,
        CONTENT_WIDTH - 2 * box.padX - box.border,
        box.fontSize,
        1.35
      )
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
      inlineMathTextHeight(item, textWidth, size, style.lineHeight) + 2 * cardPadding.y * scale
  );
  return sum(heights) + style.gap * scale * (items.length - 1);
}

function codeHeight(code: string, width: number, style: SlideFit["code"], scale: number): number {
  const size = style.fontSize * scale;
  const { padding } = SLIDE_SIZES.code;
  // Tab được vẽ rộng 4 dấu cách (tabSize của <pre>).
  let end = code.length;
  while (code[end - 1] === "\n") end -= 1;
  const text = code.slice(0, end).replace(/\t/g, "    ");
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
    (card) => inlineMathTextHeight(card, width, size, style.lineHeight) + 2 * style.padY * scale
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

  const textWidth = textColumnWidth(withImage);
  const formulaInner = textWidth - 2 * SLIDE_SIZES.formula.padX - SLIDE_SIZES.formula.border;
  const formulaSize = slide.formula_latex
    ? fitFormulaSize(slide.formula_latex, formulaInner)
    : 34;
  const drawn = shownElements(slide);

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
    const formulaBoxSpacing = 2 * SLIDE_SIZES.formula.padY + SLIDE_SIZES.blockGap;
    const formula = slide.formula_latex
      ? formulaHeight(slide.formula_latex, formulaSize * scale, formulaBoxSpacing)
      : 0;
    const codeBox = slide.code_block ? codeHeight(slide.code_block, textWidth, code, scale) : 0;
    const elementsBox =
      drawn.length > 0
        ? elementsHeight(drawn, textWidth, scale) +
          (slide.bullets.length > 0 ? ELEMENT_SIZES.gap * scale : 0)
        : 0;
    const { summaryPadX, summaryPadY } = SLIDE_SIZES.bullet;
    const cardPadding =
      slide.layout === "summary" ? { x: summaryPadX, y: summaryPadY } : undefined;
    return (
      formula +
      codeBox +
      elementsBox +
      listHeight(slide.bullets, textWidth, bullet, scale, cardPadding)
    );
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
  const codeSizes: number[] = [];
  if (slide.layout === "two_column") {
    if (slide.left_column?.length || slide.right_column?.length) textSizes.push(column.fontSize);
  } else if (slide.layout === "visual_focus") {
    if (slide.bullets.length) textSizes.push(card.fontSize);
  } else if (slide.layout !== "title") {
    if (slide.bullets.length) textSizes.push(bullet.fontSize);
    if (slide.formula_latex) textSizes.push(formulaSize * KATEX_SCALE);
    if (drawn.length) {
      const sizes = elementTextSizes(drawn, textWidth);
      textSizes.push(...sizes.text);
      codeSizes.push(...sizes.code);
    }
    if (slide.code_block) codeSizes.push(code.fontSize);
  }
  const tooDense =
    textSizes.some((size) => size * bodyScale < MIN_TEXT_SIZE) ||
    codeSizes.some((size) => size * bodyScale < MIN_CODE_SIZE);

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
