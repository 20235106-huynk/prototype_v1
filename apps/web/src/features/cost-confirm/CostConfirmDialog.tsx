"use client";

/** Hộp xác nhận số credit sẽ bị trừ, hiện trước khi chạy. Bấm Esc cũng là hủy. */
import React, { useEffect, useRef } from "react";
import { Button } from "@/ui";

export function CostConfirmDialog({
  title,
  cost,
  balance,
  onConfirm,
  onCancel,
}: {
  title: string;
  cost: number;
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
      className="m-auto w-[calc(100%-2rem)] max-w-md space-y-4 rounded-2xl border border-border bg-surface p-6 text-fg backdrop:bg-black/60"
    >
      <h2 id="cost-title" className="text-lg font-semibold">
        {title}
      </h2>
      <p className="text-base">
        Việc này sẽ trừ <strong>{cost} credit</strong>. Bạn đang có {balance} credit. Nếu hệ thống
        làm lỗi, bạn được hoàn lại.
      </p>
      <div className="flex justify-end gap-3">
        <Button type="button" variant="secondary" onClick={onCancel}>
          Hủy
        </Button>
        <Button type="button" onClick={onConfirm}>
          Đồng ý, trừ {cost} credit
        </Button>
      </div>
    </dialog>
  );
}
