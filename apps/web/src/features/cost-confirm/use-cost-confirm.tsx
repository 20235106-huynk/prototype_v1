"use client";

/** Luồng chung cho việc tốn credit: hỏi phí, giáo viên đồng ý, rồi mới chạy. */
import React, { useState } from "react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { CostConfirmDialog } from "./CostConfirmDialog";

interface Question {
  title: string;
  cost: number;
  details?: React.ReactNode;
  answer: (agreed: boolean) => void;
}

export type QuoteResult = number | { cost: number; details?: React.ReactNode };

export interface PaidAction {
  title: string;
  /** Hỏi máy chủ phí hiện tại và chi tiết kèm theo (nếu có). */
  quote: () => Promise<QuoteResult>;
  /** Chạy việc, `cost` là số giáo viên đã đồng ý (gửi làm expected_cost). */
  start: (cost: number) => Promise<unknown>;
  /** Phí đã ghi sẵn trên nút: bấm nút là đồng ý số đó, không hỏi thêm. */
  shownCost?: number;
}

function normalizeQuote(result: QuoteResult): { cost: number; details?: React.ReactNode } {
  return typeof result === "number" ? { cost: result } : result;
}

export function useCostConfirm() {
  const { user, refreshUser } = useAuth();
  const [question, setQuestion] = useState<Question | null>(null);

  const ask = (title: string, cost: number, details?: React.ReactNode) =>
    new Promise<boolean>((resolve) => {
      refreshUser();
      const answer = (agreed: boolean) => {
        setQuestion(null);
        resolve(agreed);
      };
      setQuestion({ title, cost, details, answer });
    });

  /**
   * Trả false khi giáo viên không đồng ý. Phí 0 thì chạy luôn. Máy chủ báo phí vừa đổi
   * (409 cost_changed, chưa trừ tiền) thì hỏi lại giá mới.
   */
  const runPaid = async ({ title, quote, start, shownCost }: PaidAction) => {
    let { cost, details } =
      shownCost !== undefined
        ? { cost: shownCost, details: undefined }
        : normalizeQuote(await quote());
    let mustAsk = shownCost === undefined && cost > 0;
    for (;;) {
      if (mustAsk && !(await ask(title, cost, details))) return false;
      try {
        await start(cost);
        return true;
      } catch (err) {
        if (!(err instanceof ApiError && err.conflict?.code === "cost_changed")) throw err;
        const next = normalizeQuote(await quote());
        // Hỏi lại vẫn ra số cũ thì dừng, không lặp mãi.
        if (next.cost === cost) throw err;
        cost = next.cost;
        details = next.details;
        mustAsk = cost > 0;
      }
    }
  };

  /** Đặt ngoài mọi fieldset có thể bị khóa, nếu không nút trong hộp cũng khóa theo. */
  const costDialog = question && (
    <CostConfirmDialog
      title={question.title}
      cost={question.cost}
      details={question.details}
      balance={user?.credit_balance ?? 0}
      onConfirm={() => question.answer(true)}
      onCancel={() => question.answer(false)}
    />
  );

  return { runPaid, costDialog };
}
