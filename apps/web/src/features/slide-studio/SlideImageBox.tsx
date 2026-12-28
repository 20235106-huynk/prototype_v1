"use client";

/** Khung hình của một slide: nhờ AI tạo hoặc tải hình của giáo viên. */
import React from "react";
import type { Figure, SlideSpec } from "@lecture/design-system";
import { Badge, Button, FieldLabel, Input, Textarea } from "@/ui";
import { FigureEditor } from "./FigureEditor";
import { shownHint } from "./image-requests";

export function SlideImageBox({
  slide,
  costPerImage,
  disabled,
  hintDisabled = false,
  aiDisabled,
  creating = false,
  unsavedNew = false,
  onHintChange,
  onCreate,
  onAttach,
  onRemove,
  onUpdateFigure,
}: {
  slide: SlideSpec;
  costPerImage: number | null;
  /** Slide đang được xử lý: khóa mọi thao tác hình. */
  disabled: boolean;
  /** Khóa ô gợi ý khi slide đang được AI xử lý. */
  hintDisabled?: boolean;
  /** Bài đang có lần chạy AI khác: chỉ khóa nút tạo bằng AI. */
  aiDisabled: boolean;
  /** Đang gửi lệnh tạo hình: hiện loading và khóa nút. */
  creating?: boolean;
  /** Slide mới chưa lưu: khóa tạo và thêm hình tới khi lưu xong. */
  unsavedNew?: boolean;
  onHintChange: (text: string) => void;
  onCreate: () => void;
  onAttach: (file: File) => void;
  onRemove: () => void;
  onUpdateFigure: (figure: Figure) => void;
}) {
  const hasImage = Boolean(slide.image_url || slide.image_key || slide.figure);

  // TODO(PR-FE-17): Gói môn có figure_kinds thì nút tạo bằng AI kèm lời nhắc hình có thể sai chi
  //   tiết.
  // TODO(PR-LIB-06): Thêm nút mở ElementLibraryModal để chọn hình có sẵn của môn.
  return (
    <div className="space-y-2 rounded-xl border border-border bg-canvas-subtle p-3">
      <p className="text-xs font-medium">
        Hình minh họa {slide.image_source === "ai" && <Badge variant="warning">Hình AI</Badge>}
      </p>
      {unsavedNew && (
        <p className="text-xs text-fg-muted">
          Đang chờ lưu slide mới, lưu xong mới tạo hoặc thêm hình được.
        </p>
      )}
      <div>
        <FieldLabel htmlFor="slide-image-hint">Gợi ý hình cho AI</FieldLabel>
        <Textarea
          id="slide-image-hint"
          rows={2}
          maxLength={1000}
          placeholder="Để trống thì AI vẽ theo tên slide."
          disabled={hintDisabled}
          value={shownHint(slide)}
          onChange={(e) => onHintChange(e.target.value)}
        />
      </div>
      {slide.image_source === "drawn" && slide.figure && (
        <FigureEditor
          key={slide.slide_id}
          figure={slide.figure}
          disabled={disabled}
          onSave={onUpdateFigure}
        />
      )}
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          loading={creating}
          disabled={disabled || aiDisabled}
          onClick={onCreate}
        >
          Tạo bằng AI{costPerImage !== null && ` (${costPerImage} credit)`}
        </Button>
        {hasImage && (
          <Button type="button" variant="ghost" size="sm" disabled={disabled} onClick={onRemove}>
            Gỡ hình
          </Button>
        )}
      </div>
      <p className="text-xs text-fg-muted">
        Hình minh họa AI không có chữ và sẽ được lưu vào kho hình chung của môn học.
      </p>
      <FieldLabel htmlFor="slide-image">Thêm hình của tôi (miễn phí)</FieldLabel>
      <Input
        id="slide-image"
        key={slide.slide_id}
        type="file"
        accept=".png,.jpg,.jpeg,.webp"
        disabled={disabled}
        onChange={(e) => e.target.files?.[0] && onAttach(e.target.files[0])}
      />
    </div>
  );
}
