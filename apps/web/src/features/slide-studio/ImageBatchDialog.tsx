"use client";

/** Hộp thoại chọn nhiều slide chưa có hình để AI tạo một lượt. */
import React from "react";
import type { SlideSpec } from "@lecture/design-system";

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

export function ImageBatchDialog(_props: ImageBatchDialogProps): React.JSX.Element | null {
  return null;
}
