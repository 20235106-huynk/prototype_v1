"use client";

/** Chọn nhiều slide chưa có hình để AI tạo một lượt. */
import React, { useEffect, useState } from "react";
import type { SlideSpec } from "@lecture/design-system";
import { Button, CheckboxField } from "@/ui";
import { emptyFrames, shownHint } from "./image-requests";

export function ImageBatchPanel({
  slides,
  isSlideLocked,
  costPerImage,
  disabled,
  aiDisabled,
  creating = false,
  warnAiFigure = false,
  onCreate,
}: {
  slides: SlideSpec[];
  isSlideLocked: (slideId: string) => boolean;
  costPerImage: number | null;
  disabled: boolean;
  aiDisabled: boolean;
  creating?: boolean;
  warnAiFigure?: boolean;
  onCreate: (slideIds: string[]) => void;
}) {
  const frames = emptyFrames(slides, isSlideLocked);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const validIds = new Set(frames.map((s) => s.slide_id));
  const frameKey = frames.map((s) => s.slide_id).join(",");

  useEffect(() => {
    const valid = new Set(frameKey ? frameKey.split(",") : []);
    setSelectedIds((prev) => {
      const next = prev.filter((id) => valid.has(id));
      return next.length === prev.length ? prev : next;
    });
  }, [frameKey]);

  if (frames.length < 2) return null;

  const activeSelected = selectedIds.filter((id) => validIds.has(id));
  const selectedSet = new Set(activeSelected);
  const selectedCount = activeSelected.length;

  function toggle(slideId: string, checked: boolean) {
    setSelectedIds((prev) => {
      if (checked) return prev.includes(slideId) ? prev : [...prev, slideId];
      return prev.filter((id) => id !== slideId);
    });
  }

  return (
    <div className="space-y-3 rounded-xl border border-border bg-canvas-subtle p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-medium">Tạo hình cho nhiều slide</p>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => setSelectedIds(frames.map((s) => s.slide_id))}
          >
            Chọn tất cả
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={selectedCount === 0}
            onClick={() => setSelectedIds([])}
          >
            Bỏ chọn
          </Button>
        </div>
      </div>

      <div className="max-h-80 space-y-2 overflow-y-auto">
        {frames.map((slide) => (
          <div key={slide.slide_id}>
            <CheckboxField
              checked={selectedSet.has(slide.slide_id)}
              onChange={(checked) => toggle(slide.slide_id, checked)}
              label={`Slide ${slide.slide_number}: ${slide.title}`}
              description={shownHint(slide) || undefined}
            />
          </div>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          loading={creating}
          disabled={selectedCount === 0 || disabled || aiDisabled}
          onClick={() => onCreate(activeSelected)}
        >
          Tạo {selectedCount} hình bằng AI
          {costPerImage !== null && ` (${selectedCount * costPerImage} credit)`}
        </Button>
        <span className="text-xs text-fg-muted">
          Hình không có chữ và sẽ được lưu vào kho hình chung của môn học.
        </span>
        {warnAiFigure && (
          <span className="text-xs text-fg-muted">
            Hình AI có thể sai chi tiết, không nên dùng cho sơ đồ cần số liệu chính xác.
          </span>
        )}
      </div>
    </div>
  );
}
