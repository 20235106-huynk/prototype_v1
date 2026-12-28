"use client";

/** Hộp xác nhận số credit sẽ bị trừ, hiện trước khi chạy. Bấm Esc cũng là hủy. */
import React, { useEffect, useRef } from "react";
import { Button } from "@/ui";

export function CostConfirmDialog({
  title,
  cost,
  details,
  balance,
  onConfirm,
  onCancel,
}: {
  title: string;
  cost: number;
  details?: React.ReactNode;
  balance: number;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => dialog.current?.showModal(), []);

  return (
    <dialog
      ref={dialog}
      onCancel={onCancel}
      aria-labelledby="cost-title"
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-2xl border border-border bg-surface p-6 text-fg backdrop:bg-black/60"
    >
      <div className="flex max-h-[80vh] flex-col gap-4">
        <h2 id="cost-title" className="shrink-0 text-lg font-semibold">
          {title}
        </h2>
        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto">
          <p className="text-base">
            Việc này sẽ trừ <strong>{cost} credit</strong>. Bạn đang có {balance} credit. Nếu hệ
            thống làm lỗi, bạn được hoàn lại.
          </p>
          {details}
        </div>
        <div className="flex shrink-0 justify-end gap-3">
          <Button type="button" variant="secondary" onClick={onCancel}>
            Hủy
          </Button>
          <Button type="button" onClick={onConfirm}>
            Đồng ý, trừ {cost} credit
          </Button>
        </div>
      </div>
    </dialog>
  );
}
