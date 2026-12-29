"use client";

/** Hộp thoại chọn nhiều slide chưa có hình để AI tạo một lượt. */
import React, { useEffect, useId, useRef, useState } from "react";
import type { SlideSpec } from "@lecture/design-system";
import { Button, Card, CardContent, CardHeader, CardTitle, CheckboxField } from "@/ui";
import { emptyFrames, shownHint } from "./image-requests";

export interface ImageBatchDialogProps {
  open: boolean;
  onClose: () => void;
  slides: SlideSpec[];
  isSlideLocked: (slideId: string) => boolean;
  costPerImage: number | null;
  disabled: boolean;
  aiDisabled: boolean;
  creating?: boolean;
  warnAiFigure?: boolean;
  onCreate: (slideIds: string[]) => void;
}

export function ImageBatchDialog(props: ImageBatchDialogProps): React.JSX.Element | null {
  if (!props.open) return null;
  return <ImageBatchDialogContent {...props} />;
}

function ImageBatchDialogContent({
  onClose,
  slides,
  isSlideLocked,
  costPerImage,
  disabled,
  aiDisabled,
  creating = false,
  warnAiFigure = false,
  onCreate,
}: ImageBatchDialogProps) {
  const titleId = useId();
  const panelRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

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

  // Mở hộp thoại thì đưa con trỏ vào khung; đóng thì trả về nút đã mở.
  useEffect(() => {
    const previous =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    panelRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCloseRef.current();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      if (previous && previous.isConnected) previous.focus();
    };
  }, []);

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
    <div
      ref={panelRef}
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      tabIndex={-1}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-3 outline-none backdrop-blur-xs sm:p-4"
    >
      <Card className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden shadow-floating">
        <CardHeader className="shrink-0">
          <CardTitle id={titleId}>Tạo hình cho nhiều slide</CardTitle>
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>
            Đóng
          </Button>
        </CardHeader>

        <CardContent className="flex-1 space-y-4 overflow-y-auto">
          {frames.length === 0 ? (
            <p className="text-sm text-fg-muted">Mọi slide đều đã có hình.</p>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-end gap-2">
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
                  onClick={() => {
                    onCreate(activeSelected);
                    onClose();
                  }}
                >
                  Tạo {selectedCount} hình bằng AI
                  {costPerImage !== null && ` (${selectedCount * costPerImage} credit)`}
                </Button>
                <span className="text-xs text-fg-muted">
                  Hình AI không có chữ và được lưu vào kho chung của môn.
                </span>
                {warnAiFigure && (
                  <span className="text-xs text-fg-muted">
                    Không dùng hình AI cho sơ đồ cần số liệu chính xác.
                  </span>
                )}
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
