"use client";

/** Hộp thoại tra cứu sổ cái sử dụng và hoàn trả credit. */
import React, { useEffect } from "react";
import type { CreditTransactionItem, CreditTransactionType } from "@lecture/design-system";
import { Alert, Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/ui";

export interface TransactionTypeMeta {
  label: string;
  variant: "success" | "neutral";
}

/** Ánh xạ loại giao dịch sang nhãn tiếng Việt và màu hiển thị (xanh cho cộng/hoàn, trung tính cho trừ). */
export function getTransactionTypeMeta(
  txType: CreditTransactionType,
  amount: number
): TransactionTypeMeta {
  switch (txType) {
    case "admin_grant":
      return { label: "Cấp thêm", variant: "success" };
    case "job_refund":
      return { label: "Hoàn tiền", variant: "success" };
    case "job_charge":
      return { label: "Trừ phí", variant: "neutral" };
    case "admin_deduct":
      return { label: "Điều chỉnh trừ", variant: "neutral" };
    default:
      return amount > 0
        ? { label: "Cộng credit", variant: "success" }
        : { label: "Trừ credit", variant: "neutral" };
  }
}

export function formatCreditDelta(amount: number): string {
  return amount > 0 ? `+${amount}` : String(amount);
}

export function formatTransactionTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export interface CreditHistoryModalProps {
  open: boolean;
  balance?: number | null;
  transactions: CreditTransactionItem[];
  loading?: boolean;
  error?: string;
  onRetry?: () => void;
  onClose: () => void;
}

export function CreditHistoryModal({
  open,
  balance = null,
  transactions,
  loading = false,
  error = "",
  onRetry,
  onClose,
}: CreditHistoryModalProps) {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="credit-history-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
    >
      <Card className="flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden shadow-floating">
        <CardHeader className="shrink-0">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle id="credit-history-title">Lịch sử sử dụng &amp; hoàn trả credit</CardTitle>
              {balance !== null && (
                <Badge variant="brand" className="tabular-nums">
                  Số dư: {balance} credit
                </Badge>
              )}
            </div>
            <CardDescription>
              Sổ cái cộng, trừ phí bài giảng và hoàn tiền tự động (tối đa 50 giao dịch gần nhất)
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            {onRetry && (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                loading={loading}
                onClick={onRetry}
              >
                Làm mới
              </Button>
            )}
            <Button type="button" variant="ghost" size="sm" onClick={onClose}>
              Đóng
            </Button>
          </div>
        </CardHeader>

        <CardContent className="overflow-y-auto p-0">
          {error ? (
            <div className="space-y-3 p-6">
              <Alert variant="danger">{error}</Alert>
              {onRetry && (
                <Button type="button" variant="secondary" size="sm" onClick={onRetry}>
                  Thử tải lại
                </Button>
              )}
            </div>
          ) : loading && transactions.length === 0 ? (
            <p className="p-8 text-center text-sm text-fg-muted">Đang tải lịch sử credit...</p>
          ) : transactions.length === 0 ? (
            <p className="p-8 text-center text-sm text-fg-muted">
              Chưa có giao dịch credit nào.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left">
                <thead>
                  <tr className="border-b border-border bg-canvas-subtle text-xs font-medium text-fg-muted">
                    <th scope="col" className="whitespace-nowrap px-4 py-3">
                      Thời gian
                    </th>
                    <th scope="col" className="whitespace-nowrap px-4 py-3">
                      Loại giao dịch
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Nội dung
                    </th>
                    <th scope="col" className="whitespace-nowrap px-4 py-3 text-right">
                      Biến động
                    </th>
                    <th scope="col" className="whitespace-nowrap px-4 py-3 text-right">
                      Số dư sau
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border text-sm">
                  {transactions.map((tx) => {
                    const meta = getTransactionTypeMeta(tx.tx_type, tx.amount);
                    const isPositive = tx.amount > 0;
                    return (
                      <tr
                        key={tx.id}
                        className="transition-colors hover:bg-surface-muted/60"
                      >
                        <td className="whitespace-nowrap px-4 py-3 text-xs tabular-nums text-fg-muted">
                          {formatTransactionTime(tx.created_at)}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3">
                          <Badge variant={meta.variant} className="whitespace-nowrap">
                            {meta.label}
                          </Badge>
                        </td>
                        <td className="max-w-xs px-4 py-3 text-fg break-words">
                          {tx.description || "—"}
                        </td>
                        <td
                          className={`whitespace-nowrap px-4 py-3 text-right font-semibold tabular-nums ${
                            isPositive ? "text-success" : "text-fg-secondary"
                          }`}
                        >
                          {formatCreditDelta(tx.amount)}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-right font-medium tabular-nums text-fg">
                          {tx.balance_after}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
