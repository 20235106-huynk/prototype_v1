"use client";

/** Hộp thoại xem lịch sử cộng, trừ và hoàn credit. */
import React from "react";
import type { CreditTransactionItem } from "@lecture/design-system";
import { Button, Card, CardContent, CardHeader, CardTitle } from "@/ui";

export interface CreditHistoryModalProps {
  open: boolean;
  transactions: CreditTransactionItem[];
  onClose: () => void;
}

export function CreditHistoryModal({ open, transactions, onClose }: CreditHistoryModalProps) {
  if (!open) return null;

  // TODO(PR-FE-08): Đóng được bằng phím Esc và bấm ra ngoài hộp thoại.
  return (
    <div
      role="dialog"
      aria-modal="true"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
    >
      <Card className="max-h-[90vh] w-full max-w-2xl overflow-y-auto">
        <CardHeader>
          <CardTitle>Lịch sử credit</CardTitle>
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>
            Đóng
          </Button>
        </CardHeader>
        <CardContent>
          {/* TODO(PR-FE-08): Hiện thành bảng có nhãn loại giao dịch; cộng và hoàn tiền màu xanh.
              */}
          <ul className="space-y-2 text-sm">
            {transactions.map((tx) => (
              <li key={tx.id} className="flex justify-between gap-3">
                <span>
                  {new Date(tx.created_at).toLocaleString("vi-VN")} · {tx.description}
                </span>
                <span className="shrink-0">
                  {tx.amount > 0 ? `+${tx.amount}` : tx.amount} → {tx.balance_after}
                </span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
