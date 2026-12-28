"use client";

/** Giáo viên sửa và nghe thử lời đọc từng slide trước khi dựng video. */
import React, { useRef } from "react";
import type { NarrationSlide, SlideSpec } from "@lecture/design-system";
import { Alert, Badge, Button, FieldLabel, Textarea } from "@/ui";

export type NarrationReviewSlide = NarrationSlide & Pick<SlideSpec, "slide_number">;

export interface NarrationReviewProps {
  slides: NarrationReviewSlide[];
  /** Slide đã đổi nội dung sau khi viết lời đọc. */
  outdatedSlideIds: string[];
  /** Lời đọc cũ từng sửa tay, đang chờ giáo viên chọn cách xử lý. */
  waitingSlideIds: string[];
  /** Lời đọc đã lưu còn LaTeX, mũi tên hoặc Markdown. */
  symbolSlideIds: string[];
  previewsLeft: number;
  previewCost?: number;
  onChange: (slideId: string, narrationScript: string) => void;
  onPreview: (slideId: string) => void;
  /** Cho AI viết lại lời đọc của slide này, kể cả lời đã sửa tay. */
  onRewrite: (slideId: string) => void;
  /** Slide đã đổi nhưng lời đọc vẫn đúng. */
  onConfirm: (slideId: string) => void;
  rewriteDisabled: boolean;
  /** Khóa khi đang chờ máy chủ, để bấm đúp không gửi hai yêu cầu. */
  previewDisabled: boolean;
  confirmDisabled?: boolean;
}

export function NarrationReview({
  slides,
  outdatedSlideIds,
  waitingSlideIds,
  symbolSlideIds,
  previewsLeft,
  previewCost = 0,
  onChange,
  onPreview,
  onRewrite,
  onConfirm,
  rewriteDisabled,
  previewDisabled,
  confirmDisabled = false,
}: NarrationReviewProps) {
  const textareas = useRef<Record<string, HTMLTextAreaElement | null>>({});
  const waitingSlides = slides.filter((slide) => waitingSlideIds.includes(slide.slide_id));

  return (
    <div className="space-y-4">
      <p className="text-xs text-fg-muted">
        Còn {previewsLeft} lượt nghe thử miễn phí hôm nay
        {previewCost > 0 && ` (vượt hạn mức thu ${previewCost} credit/lượt mới)`}.
      </p>
      {waitingSlides.length > 0 && (
        <Alert variant="warning">
          {waitingSlides.length} slide có lời đọc bạn từng sửa đang chờ bạn chọn (Slide{" "}
          {waitingSlides.map((slide) => slide.slide_number).join(", ")}).
        </Alert>
      )}
      {slides.map((slide) => {
        const isOutdated = outdatedSlideIds.includes(slide.slide_id);
        return (
          <div key={slide.slide_id} className="space-y-2">
            <FieldLabel htmlFor={slide.slide_id}>
              Slide {slide.slide_number}: {slide.title}
            </FieldLabel>
            {isOutdated && <Badge variant="warning">Lời đọc cần xem lại</Badge>}
            {symbolSlideIds.includes(slide.slide_id) && (
              <Badge variant="warning">Lời đọc còn ký hiệu</Badge>
            )}
            <Textarea
              ref={(el) => {
                textareas.current[slide.slide_id] = el;
              }}
              id={slide.slide_id}
              rows={3}
              value={slide.narration_script}
              onChange={(e) => onChange(slide.slide_id, e.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={previewDisabled || !slide.narration_script.trim()}
                onClick={() => onPreview(slide.slide_id)}
              >
                Nghe thử{previewCost > 0 && ` (${previewCost} credit)`}
              </Button>
              {(slide.narration_script || isOutdated) && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={rewriteDisabled}
                  onClick={() => onRewrite(slide.slide_id)}
                >
                  Cho AI viết lại
                </Button>
              )}
              {isOutdated && (
                <>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => textareas.current[slide.slide_id]?.focus()}
                  >
                    Tự sửa
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={confirmDisabled}
                    onClick={() => onConfirm(slide.slide_id)}
                  >
                    Vẫn khớp
                  </Button>
                </>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
