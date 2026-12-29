"use client";

/** Thông báo ngắn nổi ở cuối màn hình, kèm một việc làm được ngay. */
import React from "react";

export interface ToastProps {
  message: string;
  actionLabel: string;
  onAction: () => void;
  onClose: () => void;
}

export function Toast(_props: ToastProps): React.JSX.Element | null {
  return null;
}
