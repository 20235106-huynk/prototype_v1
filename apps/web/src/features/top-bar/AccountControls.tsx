"use client";

/** Góc phải của thanh trên cùng: số credit và menu tài khoản. Dùng chung cho mọi trang của giáo viên. */
import Link from "next/link";
import React, { useCallback, useEffect, useRef, useState } from "react";
import type { CreditOverview } from "@lecture/design-system";
import { CreditHistoryModal } from "@/features/credits/CreditHistoryModal";
import { API_BASE, getCredits } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Button, ThemeToggle } from "@/ui";

const MENU_ITEM =
  "block w-full cursor-pointer rounded-lg px-3 py-2 text-left text-sm text-fg-secondary hover:bg-surface-muted hover:text-fg";

export function AccountControls({ showPages = false }: { showPages?: boolean }) {
  const { token, user, signOut, signOutEverywhere, refreshUser } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [confirmLogoutAll, setConfirmLogoutAll] = useState(false);
  const [overview, setOverview] = useState<CreditOverview | null>(null);
  const { busy, error, run } = useAction();
  const logoutAllAction = useAction();
  const requestId = useRef(0);
  const menuRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);

  const closeMenu = useCallback(() => {
    setMenuOpen(false);
    setConfirmLogoutAll(false);
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const onPointerDown = (event: PointerEvent) => {
      if (!menuRef.current?.contains(event.target as Node)) closeMenu();
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      closeMenu();
      triggerRef.current?.focus();
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [menuOpen, closeMenu]);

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
    setHistoryOpen(true);
    loadCredits();
  };

  const closeHistory = useCallback(() => {
    requestId.current += 1;
    setHistoryOpen(false);
    setOverview(null);
  }, []);

  const balance = user?.credit_balance ?? overview?.credit_balance ?? null;

  return (
    <div className="flex shrink-0 items-center gap-2">
      <Button
        type="button"
        variant="secondary"
        size="sm"
        onClick={openHistory}
        title="Xem lịch sử sử dụng & hoàn trả credit"
        className="tabular-nums"
      >
        <span className="h-2 w-2 rounded-full bg-brand" aria-hidden="true" />
        <span>
          {balance ?? "—"}
          <span className="sr-only sm:not-sr-only"> credit</span>
        </span>
      </Button>
      <div className="hidden sm:block">
        <ThemeToggle />
      </div>
      <div ref={menuRef} className="relative">
        <Button
          ref={triggerRef}
          type="button"
          variant="secondary"
          size="sm"
          aria-expanded={menuOpen}
          onClick={() => (menuOpen ? closeMenu() : setMenuOpen(true))}
        >
          Tài khoản
        </Button>
        {menuOpen && (
          <div className="absolute right-0 top-full z-50 mt-2 w-72 max-w-[calc(100vw-2rem)] rounded-xl border border-border bg-surface p-1.5 shadow-floating">
            <div className="mb-1.5 flex items-center justify-between border-b border-border px-3 pb-1.5 text-sm text-fg-secondary sm:hidden">
              Nền sáng hoặc tối
              <ThemeToggle />
            </div>
            {showPages && (
              <div className="mb-1.5 border-b border-border pb-1.5">
                <Link href="/curricula" className={MENU_ITEM} onClick={closeMenu}>
                  Chương trình của tôi
                </Link>
                <Link href="/pronunciations" className={MENU_ITEM} onClick={closeMenu}>
                  Cách đọc của tôi
                </Link>
              </div>
            )}
            {user?.role === "admin" && (
              <a href={`${API_BASE}/admin`} target="_blank" rel="noreferrer" className={MENU_ITEM}>
                Quản trị
              </a>
            )}
            <button type="button" className={MENU_ITEM} onClick={signOut}>
              Đăng xuất
            </button>
            {!confirmLogoutAll ? (
              <button type="button" className={MENU_ITEM} onClick={() => setConfirmLogoutAll(true)}>
                Đăng xuất khỏi mọi thiết bị
              </button>
            ) : (
              <div role="alert" className="space-y-2 rounded-lg bg-warning-subtle p-3 text-xs text-warning">
                <p>
                  Mọi máy đang đăng nhập tài khoản này, kể cả máy này, sẽ phải đăng nhập lại. Nội
                  dung chưa lưu sẽ mất.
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
            )}
          </div>
        )}
      </div>
      <CreditHistoryModal
        open={historyOpen}
        balance={overview?.credit_balance ?? user?.credit_balance ?? null}
        transactions={overview?.transactions ?? []}
        loading={busy}
        error={error}
        onRetry={loadCredits}
        onClose={closeHistory}
      />
    </div>
  );
}
