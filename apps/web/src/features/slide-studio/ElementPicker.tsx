"use client";

/** Hộp thoại chọn loại khối chuyên môn để thêm vào slide. */
import React from "react";
import type { SlideElementType } from "@lecture/design-system";

export interface ElementPickerProps {
  open: boolean;
  /** Tên loại khối môn này hay dùng, hiện thành nhóm đầu tiên. */
  suggested: readonly string[];
  onPick: (type: SlideElementType) => void;
  onClose: () => void;
}

export function ElementPicker(_props: ElementPickerProps): React.JSX.Element | null {
  return null;
}
