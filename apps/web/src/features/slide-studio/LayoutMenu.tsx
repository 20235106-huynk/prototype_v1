"use client";

/** Nút Bố cục: mở lưới tám hình minh họa để chọn. */
import React from "react";
import type { SlideLayout } from "@lecture/design-system";

export interface LayoutMenuProps {
  value: SlideLayout;
  disabled?: boolean;
  onSelect: (layout: SlideLayout) => void;
}

export function LayoutMenu(_props: LayoutMenuProps): React.JSX.Element | null {
  return null;
}
