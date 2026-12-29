"use client";

/** Nguồn tài liệu và xác nhận đối chiếu của một slide. */
import React from "react";
import type { SlideSpec } from "@lecture/design-system";
import { GroundingPanel } from "./GroundingPanel";

export function SlideSources({
  lectureId,
  slide,
  onMarkReviewed,
}: {
  lectureId: string;
  slide: SlideSpec;
  onMarkReviewed: () => void;
}): React.JSX.Element {
  return (
    <div className="space-y-3">
      <GroundingPanel
        key={`${slide.slide_id}:${(slide.source_section_ids ?? []).join(",")}`}
        lectureId={lectureId}
        slideId={slide.slide_id}
        trust={slide}
        onMarkReviewed={onMarkReviewed}
      />
      {slide.grounding_status === "needs_review" && slide.teacher_reviewed && (
        <p className="text-xs text-fg-muted">
          Bạn đã xác nhận kiểm tra slide này.
        </p>
      )}
      {slide.grounding_status === "grounded" && (
        <p className="text-xs text-fg-muted">
          Nội dung slide đã được đối chiếu với tài liệu nguồn.
        </p>
      )}
      {(slide.source_citations?.length ?? 0) > 0 && (
        <div className="space-y-1.5 rounded-xl border border-border bg-canvas-subtle p-3">
          <p className="text-xs font-medium text-fg">Trích dẫn nguồn</p>
          <ul className="list-disc space-y-1 pl-4 text-xs text-fg-muted">
            {slide.source_citations.map((citation, idx) => (
              <li key={`${citation}-${idx}`}>{citation}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
