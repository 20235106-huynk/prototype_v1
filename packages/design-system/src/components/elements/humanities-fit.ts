import type {
  CauseEffectMatrixElement,
  SourceQuoteElement,
  StatCardsElement,
  TimelineStripElement,
} from "../../types/elements";
import { BOLD_RATIO, MONO_RATIO, countLines, sum } from "../text-metrics.ts";
import { NARROW_COLUMN_WIDTH } from "./cs-fit.ts";

/** Số đo cố định (theo khung 1920) dùng chung cho HumanitiesElements và hàm ước chiều cao. Chỉ sửa ở đây. */
export const HUMANITIES_SIZES = {
  radius: 16,
  statCards: {
    cardGap: 18,
    cardPadX: 24,
    cardPadY: 20,
    accentBorder: 5,
    innerGap: 10,
    valueLineHeight: 1.18,
    labelFontSize: 24,
    labelLineHeight: 1.35,
    detailFontSize: 21,
    detailLineHeight: 1.4,
    sourceFontSize: 18,
    sourceLineHeight: 1.35,
    sourcePadTop: 8,
  },
  timeline: {
    maxHorizontalMilestones: 5,
    padX: 26,
    padY: 20,
    sectionGap: 16,
    titleFontSize: 26,
    titleLineHeight: 1.32,
    colGap: 16,
    rowGap: 14,
    dotSize: 18,
    dotGap: 12,
    lineThickness: 3,
    railWidth: 24,
    railGap: 16,
    periodFontSize: 20,
    periodLineHeight: 1.3,
    itemTitleFontSize: 23,
    itemTitleLineHeight: 1.35,
    descFontSize: 20,
    descLineHeight: 1.38,
    textGap: 4,
  },
  causeEffect: {
    padX: 24,
    padY: 20,
    rowGap: 12,
    colGap: 12,
    arrowColWidth: 44,
    arrowHeight: 20,
    dividerWidth: 2,
    headerPadY: 8,
    headerFontSize: 23,
    headerLineHeight: 1.32,
    cellPadX: 18,
    cellPadY: 12,
    cellFontSize: 23,
    cellLineHeight: 1.4,
  },
  sourceQuote: {
    padX: 30,
    padY: 24,
    borderLeft: 6,
    sectionGap: 14,
    quoteMarkSize: 64,
    quoteMarkWidth: 36,
    quoteMarkGap: 16,
    quoteFontSize: 25,
    quoteLineHeight: 1.5,
    footerPadTop: 10,
    attrFontSize: 22,
    attrLineHeight: 1.35,
    sourceFontSize: 19,
    sourceLineHeight: 1.35,
  },
} as const;

export type HumanitiesElement =
  | StatCardsElement
  | TimelineStripElement
  | CauseEffectMatrixElement
  | SourceQuoteElement;

/** Cỡ chữ con số nổi bật của stat_cards: giảm dần khi chuỗi dài để không tràn hay cắt chữ. */
export function statValueFontSize(value: string): number {
  const len = value.trim().normalize("NFC").length;
  if (len <= 9) return 52;
  if (len <= 14) return 42;
  if (len <= 22) return 34;
  return 28;
}

/** Hướng vẽ trục thời gian: ngang khi tối đa 5 mốc và cột đủ rộng, còn lại xếp dọc. */
export function timelineDirection(milestoneCount: number, width: number): "horizontal" | "vertical" {
  return milestoneCount <= HUMANITIES_SIZES.timeline.maxHorizontalMilestones &&
    width >= NARROW_COLUMN_WIDTH
    ? "horizontal"
    : "vertical";
}

function statCardsHeight(el: StatCardsElement, width: number, scale: number): number {
  const s = HUMANITIES_SIZES.statCards;
  const count = el.items.length;
  if (count === 0) return 0;

  const isVertical = width < NARROW_COLUMN_WIDTH;
  const cardWidth = isVertical ? width : (width - s.cardGap * scale * (count - 1)) / count;
  const innerW = Math.max(80, cardWidth - 2 * s.cardPadX * scale - 2);

  const cardHeights = el.items.map((item) => {
    const valueSize = statValueFontSize(item.value) * scale;
    const labelSize = s.labelFontSize * scale;
    const parts: number[] = [
      countLines(item.value, innerW, valueSize, BOLD_RATIO) * valueSize * s.valueLineHeight,
      countLines(item.label, innerW, labelSize, BOLD_RATIO) * labelSize * s.labelLineHeight,
    ];
    if (item.detail?.trim()) {
      const detailSize = s.detailFontSize * scale;
      parts.push(countLines(item.detail, innerW, detailSize) * detailSize * s.detailLineHeight);
    }
    // Luôn ước chiều cao như khi đang bật trích dẫn để bật/tắt không làm nhảy cỡ chữ.
    if (item.source?.trim()) {
      const srcSize = s.sourceFontSize * scale;
      const srcText = `Nguồn: ${item.source.trim()}`;
      parts.push(
        (s.sourcePadTop + 2) * scale + countLines(srcText, innerW, srcSize) * srcSize * s.sourceLineHeight
      );
    }
    return (
      (2 * s.cardPadY + s.accentBorder) * scale +
      4 +
      sum(parts) +
      s.innerGap * scale * (parts.length - 1)
    );
  });

  return isVertical
    ? sum(cardHeights) + s.cardGap * scale * (count - 1)
    : Math.max(0, ...cardHeights);
}

function timelineStripHeight(el: TimelineStripElement, width: number, scale: number): number {
  const s = HUMANITIES_SIZES.timeline;
  const direction = timelineDirection(el.milestones.length, width);
  const innerW = width - 2 * s.padX * scale - 2;
  const parts: number[] = [];

  if (el.title?.trim()) {
    const titleSize = s.titleFontSize * scale;
    parts.push(countLines(el.title, innerW, titleSize, BOLD_RATIO) * titleSize * s.titleLineHeight);
  }

  const periodSize = s.periodFontSize * scale;
  const itemTitleSize = s.itemTitleFontSize * scale;
  const descSize = s.descFontSize * scale;

  const textHeight = (
    m: TimelineStripElement["milestones"][number],
    colWidth: number
  ): number => {
    const safeW = Math.max(60, colWidth);
    const lines: number[] = [
      countLines(m.period, safeW, periodSize, BOLD_RATIO) * periodSize * s.periodLineHeight,
      countLines(m.title, safeW, itemTitleSize, BOLD_RATIO) * itemTitleSize * s.itemTitleLineHeight,
    ];
    if (m.description?.trim()) {
      lines.push(countLines(m.description, safeW, descSize) * descSize * s.descLineHeight);
    }
    return sum(lines) + s.textGap * scale * (lines.length - 1);
  };

  if (direction === "horizontal") {
    const count = Math.max(1, el.milestones.length);
    const colW = (innerW - s.colGap * scale * (count - 1)) / count;
    const itemHeights = el.milestones.map(
      (m) => (s.dotSize + s.dotGap) * scale + 4 + textHeight(m, colW)
    );
    parts.push(Math.max(0, ...itemHeights));
  } else {
    const textW = Math.max(100, innerW - (s.railWidth + s.railGap) * scale);
    const itemHeights = el.milestones.map((m) =>
      Math.max((s.dotSize + 8) * scale, textHeight(m, textW))
    );
    parts.push(sum(itemHeights) + s.rowGap * scale * Math.max(0, el.milestones.length - 1));
  }

  return 2 * s.padY * scale + 4 + sum(parts) + s.sectionGap * scale * Math.max(0, parts.length - 1);
}

function causeEffectMatrixHeight(
  el: CauseEffectMatrixElement,
  width: number,
  scale: number
): number {
  const s = HUMANITIES_SIZES.causeEffect;
  const isCauseEffect = el.mode !== "contrast";
  const innerW = width - 2 * s.padX * scale - 2;
  const centerW = (isCauseEffect ? s.arrowColWidth : s.dividerWidth) * scale;
  const colW = (innerW - centerW - 2 * s.colGap * scale) / 2;
  const cellInnerW = Math.max(80, colW - 2 * s.cellPadX * scale - 2);

  const headerSize = s.headerFontSize * scale;
  const headerH =
    2 * s.headerPadY * scale +
    4 +
    Math.max(
      countLines(el.left_title, cellInnerW, headerSize, BOLD_RATIO),
      countLines(el.right_title, cellInnerW, headerSize, BOLD_RATIO)
    ) *
      headerSize *
      s.headerLineHeight;

  const cellSize = s.cellFontSize * scale;
  const rowHeights = el.rows.map(
    (row) =>
      2 * s.cellPadY * scale +
      4 +
      Math.max(
        countLines(row.left, cellInnerW, cellSize),
        countLines(row.right, cellInnerW, cellSize)
      ) *
        cellSize *
        s.cellLineHeight
  );

  return (
    2 * s.padY * scale +
    4 +
    headerH +
    sum(rowHeights) +
    s.rowGap * scale * el.rows.length
  );
}

function sourceQuoteHeight(el: SourceQuoteElement, width: number, scale: number): number {
  const s = HUMANITIES_SIZES.sourceQuote;
  const innerW = width - (2 * s.padX + s.borderLeft) * scale - 2;
  const quoteW = Math.max(120, innerW - (s.quoteMarkWidth + s.quoteMarkGap) * scale);
  const quoteSize = s.quoteFontSize * scale;
  const quoteH = Math.max(
    s.quoteMarkSize * 0.85 * scale,
    countLines(el.quote, quoteW, quoteSize) * quoteSize * s.quoteLineHeight
  );

  let footerH = 0;
  const hasAttr = Boolean(el.attribution?.trim());
  const hasSrc = Boolean(el.source_section_id?.trim());
  if (hasAttr || hasSrc) {
    const attrSize = s.attrFontSize * scale;
    const srcSize = s.sourceFontSize * scale;
    const attrH = hasAttr
      ? countLines(`— ${el.attribution!.trim()}`, quoteW, attrSize, BOLD_RATIO) *
        attrSize *
        s.attrLineHeight
      : 0;
    // Luôn ước chiều cao như khi đang bật trích dẫn để bật/tắt không làm nhảy cỡ chữ.
    const srcH = hasSrc
      ? countLines(`Nguồn: ${el.source_section_id!.trim()}`, quoteW, srcSize, MONO_RATIO) *
        srcSize *
        s.sourceLineHeight
      : 0;
    footerH = (s.footerPadTop + 2) * scale + attrH + srcH + (hasAttr && hasSrc ? 6 * scale : 0);
  }

  return 2 * s.padY * scale + 4 + quoteH + (footerH ? s.sectionGap * scale + footerH : 0);
}

/** Ước chiều cao một khối nhóm Kinh tế – Xã hội – Luật – Sử ở tỉ lệ scale, tính dư để không tràn khung. */
export function humanitiesElementHeight(
  el: HumanitiesElement,
  width: number,
  scale: number
): number {
  switch (el.type) {
    case "stat_cards":
      return statCardsHeight(el, width, scale);
    case "timeline_strip":
      return timelineStripHeight(el, width, scale);
    case "cause_effect_matrix":
      return causeEffectMatrixHeight(el, width, scale);
    case "source_quote":
      return sourceQuoteHeight(el, width, scale);
  }
}

/** Cỡ chữ chính (trước khi thu) của một khối nhóm Kinh tế – Xã hội – Luật – Sử. */
export function humanitiesElementFontSizes(el: HumanitiesElement): {
  text: number[];
  code: number[];
} {
  switch (el.type) {
    case "stat_cards":
      return { text: [HUMANITIES_SIZES.statCards.labelFontSize], code: [] };
    case "timeline_strip":
      return { text: [HUMANITIES_SIZES.timeline.itemTitleFontSize], code: [] };
    case "cause_effect_matrix":
      return { text: [HUMANITIES_SIZES.causeEffect.cellFontSize], code: [] };
    case "source_quote":
      return { text: [HUMANITIES_SIZES.sourceQuote.quoteFontSize], code: [] };
  }
}
