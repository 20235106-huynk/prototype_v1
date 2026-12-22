"use client";

import Link from "next/link";
import React, { useState } from "react";
import type { CreditTransactionItem } from "@lecture/design-system";
import { CreditHistoryModal } from "@/features/credits/CreditHistoryModal";
import { API_BASE, getCredits } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button, ThemeToggle } from "@/ui";

export function TopBar() {
  const { token, user, signOut } = useAuth();
  const [history, setHistory] = useState<CreditTransactionItem[] | null>(null);
  const { error, run } = useAction();

  const openHistory = () =>
    run(async () => setHistory((await getCredits(token)).transactions));

  return (
    <header className="space-y-3 border-b border-border pb-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link href="/" className="text-xl font-bold tracking-tight text-fg">
          AI Lecture Studio
        </Link>

        <nav className="flex flex-wrap items-center gap-3 text-sm">
          <Link href="/" className="text-fg-secondary hover:text-fg">
            Bài giảng
          </Link>
          <Link href="/curricula" className="text-fg-secondary hover:text-fg">
            Chương trình của tôi
          </Link>
          {user?.role === "admin" && (
            <a
              href={`${API_BASE}/admin`}
              target="_blank"
              rel="noreferrer"
              className="text-fg-secondary hover:text-fg"
            >
              Quản trị
            </a>
          )}
          <ThemeToggle />
          <Button type="button" variant="secondary" size="sm" onClick={openHistory}>
            {user?.credit_balance} credit
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={signOut}>
            Đăng xuất
          </Button>
        </nav>
      </div>
      {error && <Alert variant="danger">{error}</Alert>}
      <CreditHistoryModal
        open={history !== null}
        transactions={history ?? []}
        onClose={() => setHistory(null)}
      />
    </header>
  );
}
