"use client";

/** Sửa thông số của hình khoa học rồi vẽ lại (0 credit). */
import React, { useState } from "react";
import { FIGURE_KIND_LABELS, type Figure } from "@lecture/design-system";
import { Button } from "@/ui";

export function FigureEditor({
  figure,
  disabled,
  onSave,
}: {
  figure: Figure;
  disabled: boolean;
  onSave: (figure: Figure) => void;
}) {
  const [open, setOpen] = useState(false);

  if (!open) {
    return (
      <Button type="button" variant="secondary" size="sm" onClick={() => setOpen(true)}>
        Sửa hình
      </Button>
    );
  }

  // TODO(PR-FE-17): Ô nhập riêng cho từng kind, tên ô bằng tiếng Việt; vẽ lại sau khi ngừng gõ;
  //   lỗi 422 hiện ngay tại ô sai và hình cũ còn nguyên.
  return (
    <div className="space-y-2">
      <p className="text-xs font-medium">{FIGURE_KIND_LABELS[figure.kind]}</p>
      <p className="text-xs text-fg-muted">Phần sửa thông số đang được xây dựng.</p>
      <div className="flex gap-2">
        <Button type="button" size="sm" disabled={disabled} onClick={() => onSave(figure)}>
          Vẽ lại (miễn phí)
        </Button>
        <Button type="button" variant="ghost" size="sm" onClick={() => setOpen(false)}>
          Đóng
        </Button>
      </div>
    </div>
  );
}
