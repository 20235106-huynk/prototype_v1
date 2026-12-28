"use client";

/** Màn hình của giáo viên khi đứng lớp: slide đang chiếu, slide kế tiếp và ghi chú. */
import React from "react";
import {
  ResponsiveSlideViewport,
  type SlideCanvasProps,
  type SlideDeckSpec,
} from "@lecture/design-system";
import { renderFormulaHtml } from "@/lib/formula";
import { Button, Card, CardContent } from "@/ui";

export interface PresenterViewProps {
  deck: SlideDeckSpec;
  slideIndex: number;
  onSlideIndexChange: (index: number) => void;
  renderImage?: SlideCanvasProps["renderImage"];
}

export function PresenterView({
  deck,
  slideIndex,
  onSlideIndexChange,
  renderImage,
}: PresenterViewProps) {
  const slide = deck.slides[slideIndex];
  const nextSlide = deck.slides[slideIndex + 1];
  if (!slide) return null;

  // TODO(PR-FE-13): Mở cửa sổ học sinh chỉ có slide, đồng bộ bằng BroadcastChannel. Khi chỉ có một
  //   màn hình thì không bao giờ hiện ghi chú.
  // TODO(PR-FE-13): Điều khiển bằng phím mũi tên, phím cách, Page Up, Page Down; thêm đồng hồ.
  // TODO(PR-FE-13): Tải sẵn slide và hình khi mở; nhắc một lần nếu còn slide chưa kiểm tra.
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="space-y-3 lg:col-span-2">
        <ResponsiveSlideViewport
          slide={slide}
          deck={deck}
          totalSlides={deck.slides.length}
          renderImage={renderImage}
          renderFormulaHtml={renderFormulaHtml}
        />
        <div className="flex gap-2">
          <Button
            type="button"
            variant="secondary"
            disabled={slideIndex === 0}
            onClick={() => onSlideIndexChange(slideIndex - 1)}
          >
            Trước
          </Button>
          <Button type="button" disabled={!nextSlide} onClick={() => onSlideIndexChange(slideIndex + 1)}>
            Tiếp
          </Button>
        </div>
      </div>
      <div className="space-y-3">
        {nextSlide && (
          <ResponsiveSlideViewport
            slide={nextSlide}
            deck={deck}
            totalSlides={deck.slides.length}
            renderImage={renderImage}
            renderFormulaHtml={renderFormulaHtml}
          />
        )}
        <Card>
          <CardContent className="whitespace-pre-wrap text-sm">{slide.speaker_notes}</CardContent>
        </Card>
      </div>
    </div>
  );
}
