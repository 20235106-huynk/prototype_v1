"use client";

/** Khung trình chiếu vẽ sẵn mọi slide chồng lên nhau trên nền đen 16:9. */
import React from "react";
import {
  ResponsiveSlideViewport,
  type SlideCanvasProps,
  type SlideDeckSpec,
  type SlideSpec,
} from "@lecture/design-system";

export interface SlideStageProps {
  deck: SlideDeckSpec;
  slideIndex: number;
  showCitations?: boolean;
  revealAnswer?: boolean;
  renderImage?: SlideCanvasProps["renderImage"];
  renderFormulaHtml?: SlideCanvasProps["renderFormulaHtml"];
  className?: string;
}

interface SlideStageItemProps {
  slide: SlideSpec;
  deck: SlideDeckSpec;
  totalSlides: number;
  active: boolean;
  showCitations: boolean;
  revealAnswer: boolean;
  renderImage?: SlideCanvasProps["renderImage"];
  renderFormulaHtml?: SlideCanvasProps["renderFormulaHtml"];
}

const SlideStageItem = React.memo(function SlideStageItem({
  slide,
  deck,
  totalSlides,
  active,
  showCitations,
  revealAnswer,
  renderImage,
  renderFormulaHtml,
}: SlideStageItemProps) {
  return (
    <div
      aria-hidden={!active}
      className="absolute inset-0"
      style={{ visibility: active ? "visible" : "hidden" }}
    >
      <ResponsiveSlideViewport
        slide={slide}
        deck={deck}
        totalSlides={totalSlides}
        showCitations={showCitations}
        revealAnswer={revealAnswer}
        renderImage={renderImage}
        renderFormulaHtml={renderFormulaHtml}
      />
    </div>
  );
});

export function SlideStage({
  deck,
  slideIndex,
  showCitations = true,
  revealAnswer = false,
  renderImage,
  renderFormulaHtml,
  className = "",
}: SlideStageProps) {
  return (
    <div
      className={`relative flex h-full w-full items-center justify-center overflow-hidden bg-black ${className}`}
      style={{ containerType: "size" }}
    >
      <div
        className="relative"
        style={{
          width: "min(100cqw, calc(100cqh * 16 / 9))",
          height: "min(100cqh, calc(100cqw * 9 / 16))",
        }}
      >
        {deck.slides.map((slide, index) => (
          <SlideStageItem
            key={slide.slide_id}
            slide={slide}
            deck={deck}
            totalSlides={deck.slides.length}
            active={index === slideIndex}
            showCitations={showCitations}
            revealAnswer={index === slideIndex && revealAnswer}
            renderImage={renderImage}
            renderFormulaHtml={renderFormulaHtml}
          />
        ))}
      </div>
    </div>
  );
}
