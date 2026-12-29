"use client";

/** Khung hình của một slide: nhờ AI tạo hoặc tải hình của giáo viên. */
import React from "react";
import type { Figure, SlideSpec } from "@lecture/design-system";
import { Badge, Button, FieldLabel, Input, Textarea } from "@/ui";
import { FigureEditor } from "./FigureEditor";
import { layoutShowsImage, shownHint } from "./image-requests";

export function SlideImageBox({
  slide,
  costPerImage,
  aiImages = true,
  disabled,
  hintDisabled = false,
  aiDisabled,
  creating = false,
  unsavedNew = false,
  warnAiFigure = false,
  onHintChange,
  onCreate,
  onOpenLibrary,
  onAttach,
  onRemove,
  onUpdateFigure,
}: {
  slide: SlideSpec;
  costPerImage: number | null;
  /** Bật/tắt tạo hình bằng AI theo cấu hình máy chủ. */
  aiImages?: boolean;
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
  /** Gói môn có hình khoa học: nhắc giáo viên khi dùng hình AI. */
  warnAiFigure?: boolean;
  onHintChange: (text: string) => void;
  onCreate: () => void;
  onOpenLibrary: () => void;
  onAttach: (file: File) => void;
  onRemove: () => void;
  onUpdateFigure: (figure: Figure) => Promise<void>;
}) {
  const hasImage = Boolean(slide.image_url || slide.image_key || slide.figure);
  const canPlaceImage = layoutShowsImage(slide.layout);

  return (
    <div className="space-y-2 rounded-xl border border-border bg-canvas-subtle p-3">
      <p className="text-xs font-medium">
        Hình minh họa {slide.image_source === "ai" && <Badge variant="warning">Hình AI</Badge>}
      </p>
      {!canPlaceImage && (
        <p className="text-xs text-warning">
          Bố cục này không có chỗ đặt hình, hãy đổi bố cục nếu muốn thêm hình.
          {hasImage && " Hình đang có vẫn được giữ và sẽ hiện lại khi đổi bố cục."}
        </p>
      )}
      {unsavedNew && (
        <p className="text-xs text-fg-muted">
          {aiImages
            ? "Đang chờ lưu slide mới, lưu xong mới tạo hoặc thêm hình được."
            : "Đang chờ lưu slide mới, lưu xong mới thêm hình được."}
        </p>
      )}
      {aiImages && (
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
      )}
      {slide.image_source === "drawn" && slide.figure && (
        // Hai key cùng cấp phải khác nhau, trùng thì React để sót khung sửa hình cũ trên trang.
        <FigureEditor
          key={`figure-${slide.slide_id}`}
          figure={slide.figure}
          onSave={onUpdateFigure}
        />
      )}
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={disabled || !canPlaceImage}
          onClick={onOpenLibrary}
        >
          Chọn từ thư viện (miễn phí)
        </Button>
        {aiImages && (
          <Button
            type="button"
            variant="secondary"
            size="sm"
            loading={creating}
            disabled={disabled || aiDisabled || !canPlaceImage}
            onClick={onCreate}
          >
            Tạo bằng AI{costPerImage !== null && ` (${costPerImage} credit)`}
          </Button>
        )}
        {hasImage && (
          <Button type="button" variant="ghost" size="sm" disabled={disabled} onClick={onRemove}>
            Gỡ hình
          </Button>
        )}
        {aiImages && warnAiFigure && (
          <span className="text-xs text-fg-muted">
            Hình AI có thể sai chi tiết, không nên dùng cho sơ đồ cần số liệu chính xác.
          </span>
        )}
      </div>
      {aiImages && (
        <p className="text-xs text-fg-muted">
          Hình minh họa AI không có chữ và sẽ được lưu vào kho hình chung của môn học.
        </p>
      )}
      <FieldLabel htmlFor="slide-image">Thêm hình của tôi (miễn phí)</FieldLabel>
      <Input
        id="slide-image"
        key={`file-${slide.slide_id}`}
        type="file"
        accept=".png,.jpg,.jpeg,.webp"
        disabled={disabled || !canPlaceImage}
        onChange={(e) => e.target.files?.[0] && onAttach(e.target.files[0])}
      />
    </div>
  );
}
