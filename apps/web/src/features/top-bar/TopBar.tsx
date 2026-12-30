"use client";

/** Thanh trên cùng của các trang ngoài bài giảng. Trong bài giảng dùng LectureBar. */
import Link from "next/link";
import { usePathname } from "next/navigation";
import React from "react";
import { AccountControls } from "./AccountControls";

const PAGES = [
  { href: "/", label: "Bài giảng" },
  { href: "/curricula", label: "Chương trình của tôi" },
  { href: "/pronunciations", label: "Cách đọc của tôi" },
];

export function TopBar() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-surface">
      <div className="flex min-h-15 flex-wrap items-center gap-x-6 gap-y-1.5 px-3 py-2 sm:px-4 lg:py-2.5">
        <Link href="/" className="text-base font-bold tracking-tight text-fg">
          AI Lecture Studio
        </Link>
        <nav className="order-last flex w-full items-center gap-1 overflow-x-auto whitespace-nowrap text-[13px] sm:text-sm lg:order-none lg:w-auto">
          {PAGES.map((page) => {
            const active = pathname === page.href;
            return (
              <Link
                key={page.href}
                href={page.href}
                aria-current={active ? "page" : undefined}
                className={`rounded-lg px-2 py-1.5 font-medium sm:px-3 ${
                  active
                    ? "bg-surface-muted text-fg"
                    : "text-fg-secondary hover:bg-surface-muted hover:text-fg"
                }`}
              >
                {page.label}
              </Link>
            );
          })}
        </nav>
        <div className="ml-auto">
          <AccountControls />
        </div>
      </div>
    </header>
  );
}
