"use client";

/** Khung hình của một slide: nhờ AI tạo hoặc tải hình của giáo viên. */
import React from "react";
import type { SlideSpec } from "@lecture/design-system";
import { Badge, Button, FieldLabel, Input } from "@/ui";

export function SlideImageBox({
  slide,
  costPerImage,
  disabled,
  onCreate,
  onAttach,
}: {
  slide: SlideSpec;
  costPerImage: number | null;
  disabled: boolean;
  onCreate: () => void;
  onAttach: (file: File) => void;
}) {
  // TODO(PR-FE-07): Sửa được gợi ý trước khi tạo, chọn nhiều slide tạo một lượt, khóa bấm đúp.
  // TODO(PR-LIB-06): Thêm nút mở ElementLibraryModal để chọn hình có sẵn của môn.
  return (
    <div className="space-y-2 rounded-xl border border-border bg-canvas-subtle p-3">
      <p className="text-xs font-medium">
        Hình minh họa {slide.image_source === "ai" && <Badge variant="warning">Hình AI</Badge>}
      </p>
      {slide.image_hint && <p className="text-xs text-fg-muted">Gợi ý: {slide.image_hint}</p>}
      <Button type="button" variant="secondary" size="sm" disabled={disabled} onClick={onCreate}>
        Tạo bằng AI{costPerImage !== null && ` (${costPerImage} credit)`}
      </Button>
      <FieldLabel htmlFor="slide-image">Thêm hình của tôi (miễn phí)</FieldLabel>
      <Input
        id="slide-image"
        key={slide.slide_id}
        type="file"
        accept=".png,.jpg,.jpeg,.webp"
        onChange={(e) => e.target.files?.[0] && onAttach(e.target.files[0])}
      />
    </div>
  );
}
