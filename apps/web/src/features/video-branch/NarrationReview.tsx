"use client";

/** Giáo viên sửa và nghe thử lời đọc từng slide trước khi dựng video. */
import React from "react";
import type { NarrationSlide } from "@lecture/design-system";
import { Badge, Button, FieldLabel, Textarea } from "@/ui";

export interface NarrationReviewProps {
  slides: NarrationSlide[];
  /** Slide đã đổi nội dung sau khi viết lời đọc. */
  outdatedSlideIds: string[];
  previewsLeft: number;
  previewCost?: number;
  onChange: (slideId: string, narrationScript: string) => void;
  onPreview: (slideId: string) => void;
}

export function NarrationReview({
  slides,
  outdatedSlideIds,
  previewsLeft,
  previewCost = 0,
  onChange,
  onPreview,
}: NarrationReviewProps) {
  // TODO(PR-FE-14): Slide có lời cũ cần ba lựa chọn: viết lại, tự sửa, xác nhận vẫn đúng.
  return (
    <div className="space-y-4">
      <p className="text-xs text-fg-muted">
        Còn {previewsLeft} lượt nghe thử miễn phí hôm nay
        {previewCost > 0 && ` (vượt hạn mức thu ${previewCost} credit/lượt mới)`}.
      </p>
      {slides.map((slide) => (
        <div key={slide.slide_id} className="space-y-2">
          <FieldLabel htmlFor={slide.slide_id}>{slide.title}</FieldLabel>
          {outdatedSlideIds.includes(slide.slide_id) && (
            <Badge variant="warning">Lời đọc cần xem lại</Badge>
          )}
          <Textarea
            id={slide.slide_id}
            rows={3}
            value={slide.narration_script}
            onChange={(e) => onChange(slide.slide_id, e.target.value)}
          />
          <Button type="button" variant="secondary" size="sm" onClick={() => onPreview(slide.slide_id)}>
            Nghe thử{previewCost > 0 && ` (${previewCost} credit)`}
          </Button>
        </div>
      ))}
    </div>
  );
}
