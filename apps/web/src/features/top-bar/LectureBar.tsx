"use client";

/** Thanh trên cùng khi mở một bài giảng: tên bài, bốn màn hình ở giữa, việc chính ở bên phải. */
import Link from "next/link";
import React from "react";
import { AccountControls } from "./AccountControls";

export function LectureBar({
  title,
  nav,
  actions,
}: {
  title?: string;
  nav?: React.ReactNode;
  actions?: React.ReactNode;
}) {
  return (
    <header className="z-30 border-b border-border bg-surface lg:sticky lg:top-0">
      <div className="flex min-h-15 flex-wrap items-center gap-x-2 gap-y-2 px-3 py-2 sm:gap-x-4 sm:px-4 lg:grid lg:grid-cols-[minmax(0,1fr)_auto_auto] lg:py-2.5 xl:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-1 basis-28 items-center gap-1 sm:basis-1/2 sm:gap-2">
          <Link
            href="/"
            aria-label="Về danh sách bài giảng"
            className="grid h-8 w-8 shrink-0 place-items-center rounded-lg text-fg-secondary hover:bg-surface-muted hover:text-fg"
          >
            <svg
              className="h-4 w-4"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="m15 5-7 7 7 7" />
            </svg>
          </Link>
          {title && (
            <h1 title={title} className="truncate text-base font-semibold text-fg">
              {title}
            </h1>
          )}
        </div>
        <div className="order-1 min-w-0 flex-1 basis-40 max-lg:basis-auto lg:order-none">{nav}</div>
        {/* Màn hình hẹp: tài khoản ở hàng tên bài, việc chính ở hàng dưới cạnh bốn màn hình. */}
        <div className="contents whitespace-nowrap lg:flex lg:items-center lg:justify-end lg:gap-2">
          {actions && <div className="order-2 shrink-0 lg:order-none">{actions}</div>}
          <AccountControls showPages />
        </div>
      </div>
    </header>
  );
}
