/** Vẽ một slide thành HTML bằng đúng SlideCanvas của web và video. build.ts đóng gói file này. */
import katex from "katex";
import { renderToStaticMarkup } from "react-dom/server";
import { SlideCanvas, type SlideMotionState } from "../../../packages/design-system/src/components/SlideCanvas";
import type { SlideDeckSpec, SlideSpec } from "../../../packages/design-system/src/types/slide";

export interface GallerySlide {
  slide: Partial<SlideSpec>;
  deck?: Partial<SlideDeckSpec>;
  width?: number;
  showCitations?: boolean;
  revealAnswer?: boolean;
  motion?: SlideMotionState;
}

export function renderSlide({
  slide,
  deck,
  width = 1920,
  showCitations,
  revealAnswer,
  motion,
}: GallerySlide): string {
  const fullSlide = {
    slide_id: "s1",
    slide_number: 1,
    layout: "bullets",
    title: "Định luật II Newton",
    bullets: [],
    left_column: [],
    right_column: [],
    source_citations: ["sec_01: Lực và gia tốc"],
    ...slide,
  } as SlideSpec;
  const fullDeck = {
    deck_title: "Vật lý 10",
    pedagogical_framework: "Mô hình 5E",
    ...deck,
  } as SlideDeckSpec;
  return renderToStaticMarkup(
    <SlideCanvas
      slide={fullSlide}
      deck={fullDeck}
      totalSlides={8}
      showCitations={showCitations}
      revealAnswer={revealAnswer}
      motion={motion}
      width={width}
      height={(width * 9) / 16}
      renderFormulaHtml={(latex: string, inline?: boolean) =>
        katex.renderToString(latex, { displayMode: !inline, throwOnError: false })
      }
    />
  );
}
