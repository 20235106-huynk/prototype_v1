"use client";

/** Hình thu nhỏ dùng chung cho cột danh sách slide và danh sách cảnh video. */
import React from "react";
import {
  ResponsiveSlideViewport,
  type SlideCanvasProps,
  type SlideDeckSpec,
  type SlideSpec,
} from "@lecture/design-system";

export type SlideThumbnailDeck = Pick<
  SlideDeckSpec,
  "deck_title" | "pedagogical_framework" | "theme" | "background_motif"
>;

export interface SlideThumbnailPreviewProps {
  slide: SlideSpec;
  deck: SlideThumbnailDeck;
  totalSlides: number;
  showCitations: boolean;
  renderImage?: SlideCanvasProps["renderImage"];
  renderFormulaHtml?: SlideCanvasProps["renderFormulaHtml"];
}

/** Chỉ vẽ lại hình thu nhỏ khi dữ liệu hiển thị của chính slide đó thay đổi. */
function areThumbnailPreviewPropsEqual(
  prev: SlideThumbnailPreviewProps,
  next: SlideThumbnailPreviewProps
): boolean {
  return (
    prev.slide === next.slide &&
    prev.deck.theme === next.deck.theme &&
    prev.deck.deck_title === next.deck.deck_title &&
    prev.deck.pedagogical_framework === next.deck.pedagogical_framework &&
    prev.deck.background_motif === next.deck.background_motif &&
    prev.totalSlides === next.totalSlides &&
    prev.showCitations === next.showCitations &&
    prev.renderImage === next.renderImage &&
    prev.renderFormulaHtml === next.renderFormulaHtml
  );
}

export const SlideThumbnailPreview = React.memo(function SlideThumbnailPreview({
  slide,
  deck,
  totalSlides,
  showCitations,
  renderImage,
  renderFormulaHtml,
}: SlideThumbnailPreviewProps): React.JSX.Element {
  return (
    <ResponsiveSlideViewport
      slide={slide}
      deck={deck}
      totalSlides={totalSlides}
      showCitations={showCitations}
      renderImage={renderImage}
      renderFormulaHtml={renderFormulaHtml}
      className="border border-border/70"
    />
  );
}, areThumbnailPreviewPropsEqual);
