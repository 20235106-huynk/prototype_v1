"use client";

import Link from "next/link";
import React, { useCallback, useRef, useState } from "react";
import type { CreditOverview } from "@lecture/design-system";
import { CreditHistoryModal } from "@/features/credits/CreditHistoryModal";
import { API_BASE, getCredits } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button, ThemeToggle } from "@/ui";

export function TopBar() {
  const { token, user, signOut, signOutEverywhere, refreshUser } = useAuth();
  const [open, setOpen] = useState(false);
  const [confirmLogoutAll, setConfirmLogoutAll] = useState(false);
  const [overview, setOverview] = useState<CreditOverview | null>(null);
  const { busy, error, run } = useAction();
  const logoutAllAction = useAction();
  const requestId = useRef(0);

  const loadCredits = useCallback(() => {
    const id = ++requestId.current;
    void run(async () => {
      const data = await getCredits(token);
      if (requestId.current !== id) return;
      setOverview(data);
      refreshUser();
    });
  }, [run, token, refreshUser]);

  const openHistory = () => {
    setOpen(true);
    loadCredits();
  };

  const closeHistory = useCallback(() => {
    requestId.current += 1;
    setOpen(false);
    setOverview(null);
  }, []);

  const topBarBalance = user?.credit_balance ?? overview?.credit_balance ?? null;
  const modalBalance = overview?.credit_balance ?? user?.credit_balance ?? null;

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
          <Link href="/pronunciations" className="text-fg-secondary hover:text-fg">
            Cách đọc của tôi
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
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={openHistory}
            title="Xem lịch sử sử dụng & hoàn trả credit"
            className="rounded-full font-medium tabular-nums"
          >
            <span className="h-2 w-2 rounded-full bg-brand" aria-hidden="true" />
            <span>{topBarBalance ?? "—"} credit</span>
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={signOut}>
            Đăng xuất
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => setConfirmLogoutAll(true)}
          >
            Đăng xuất khỏi mọi thiết bị
          </Button>
        </nav>
      </div>
      {confirmLogoutAll && (
        <Alert variant="warning">
          <div className="space-y-2">
            <p>
              Mọi máy đang đăng nhập tài khoản này, kể cả máy này, sẽ phải đăng nhập lại. Nội dung
              chưa lưu sẽ mất.
            </p>
            {logoutAllAction.error && <p className="text-danger">{logoutAllAction.error}</p>}
            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="danger"
                size="sm"
                disabled={logoutAllAction.busy}
                onClick={() => void logoutAllAction.run(signOutEverywhere)}
              >
                {logoutAllAction.busy ? "Đang đăng xuất..." : "Đăng xuất tất cả"}
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={logoutAllAction.busy}
                onClick={() => setConfirmLogoutAll(false)}
              >
                Thôi
              </Button>
            </div>
          </div>
        </Alert>
      )}
      <CreditHistoryModal
        open={open}
        balance={modalBalance}
        transactions={overview?.transactions ?? []}
        loading={busy}
        error={error}
        onRetry={loadCredits}
        onClose={closeHistory}
      />
    </header>
  );
}
