"use client";

/** Phần chỉnh của một khối chuyên môn đang chọn trên slide. */
import React from "react";
import type { SlideElement } from "@lecture/design-system";

export interface ElementPanelProps {
  elements: readonly SlideElement[];
  index: number;
  onChange: (next: SlideElement) => void;
  onRemove: () => void;
}

export function ElementPanel(_props: ElementPanelProps): React.JSX.Element | null {
  return null;
}
