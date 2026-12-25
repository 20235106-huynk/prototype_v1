"use client";

/** Luồng chung cho việc tốn credit: hỏi phí, giáo viên đồng ý, rồi mới chạy. */
import React, { useState } from "react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { CostConfirmDialog } from "./CostConfirmDialog";

interface Question {
  title: string;
  cost: number;
  answer: (agreed: boolean) => void;
}

export interface PaidAction {
  title: string;
  /** Hỏi máy chủ phí hiện tại. */
  quote: () => Promise<number>;
  /** Chạy việc, `cost` là số giáo viên đã đồng ý (gửi làm expected_cost). */
  start: (cost: number) => Promise<unknown>;
  /** Phí đã ghi sẵn trên nút: bấm nút là đồng ý số đó, không hỏi thêm. */
  shownCost?: number;
}

export function useCostConfirm() {
  const { user, refreshUser } = useAuth();
  const [question, setQuestion] = useState<Question | null>(null);

  const ask = (title: string, cost: number) =>
    new Promise<boolean>((resolve) => {
      refreshUser();
      const answer = (agreed: boolean) => {
        setQuestion(null);
        resolve(agreed);
      };
      setQuestion({ title, cost, answer });
    });

  /**
   * Trả false khi giáo viên không đồng ý. Phí 0 thì chạy luôn. Máy chủ báo phí vừa đổi
   * (409 cost_changed, chưa trừ tiền) thì hỏi lại giá mới.
   */
  const runPaid = async ({ title, quote, start, shownCost }: PaidAction) => {
    let cost = shownCost ?? (await quote());
    let mustAsk = shownCost === undefined && cost > 0;
    for (;;) {
      if (mustAsk && !(await ask(title, cost))) return false;
      try {
        await start(cost);
        return true;
      } catch (err) {
        if (!(err instanceof ApiError && err.conflict?.code === "cost_changed")) throw err;
        const newCost = await quote();
        // Hỏi lại vẫn ra số cũ thì dừng, không lặp mãi.
        if (newCost === cost) throw err;
        cost = newCost;
        mustAsk = cost > 0;
      }
    }
  };

  /** Đặt ngoài mọi fieldset có thể bị khóa, nếu không nút trong hộp cũng khóa theo. */
  const costDialog = question && (
    <CostConfirmDialog
      title={question.title}
      cost={question.cost}
      balance={user?.credit_balance ?? 0}
      onConfirm={() => question.answer(true)}
      onCancel={() => question.answer(false)}
    />
  );

  return { runPaid, costDialog };
}
