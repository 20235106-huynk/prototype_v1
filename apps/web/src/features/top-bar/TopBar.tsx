"use client";

import React from "react";
import type { User } from "@lecture/design-system";
import { API_BASE } from "@/lib/api";
import { Badge, Button, ThemeToggle } from "@/ui";

export function TopBar({
  user,
  onLogout,
}: {
  user: User | null;
  onLogout: () => void;
}) {
  return (
    <header className="mb-8 flex flex-wrap items-center justify-between gap-4 border-b border-border pb-5">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-fg">
          AI Lecture Studio
        </h1>
        <p className="text-xs text-fg-muted">
          Soạn slide trình chiếu và video bài giảng trực tiếp từ tài liệu gốc
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2.5 text-sm">
        <ThemeToggle />

        <a
          href={`${API_BASE}/docs`}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center rounded-lg border border-border bg-surface-elevated px-3 py-1.5 text-xs font-medium text-fg-secondary transition-colors hover:border-border-strong hover:text-fg"
        >
          Tài liệu API
        </a>

        {(!user || user.role === "admin") && (
          <a
            href={`${API_BASE}/admin`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center rounded-lg border border-border bg-surface-elevated px-3 py-1.5 text-xs font-medium text-fg-secondary transition-colors hover:border-border-strong hover:text-fg"
          >
            Quản trị
          </a>
        )}

        {user && (
          <>
            {/* TODO(PR-FE-08): Cho huy hiệu credit thành nút mở CreditHistoryModal, tải lại danh
                sách mỗi lần mở. */}
            <Badge variant="success" className="px-3 py-1 text-xs">
              <span className="inline-block h-1.5 w-1.5 rounded-full bg-current" />
              {user.credit_balance} credits
            </Badge>
            <Button variant="ghost" size="sm" onClick={onLogout}>
              Đăng xuất
            </Button>
          </>
        )}
      </div>
    </header>
  );
}
