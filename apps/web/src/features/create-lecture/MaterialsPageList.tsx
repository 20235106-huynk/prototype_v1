"use client";

/** Cột trái trang Tài liệu: danh sách số trang của tài liệu có chia trang, tô đậm khoảng đang chọn. */
import React, { useEffect, useRef } from "react";
import type { PageSelection } from "./page-range";

export function MaterialsPageList({
  pageCount,
  pages,
  viewPage,
  onSelectPage,
}: {
  pageCount: number;
  pages: PageSelection;
  viewPage: number;
  onSelectPage: (page: number) => void;
}) {
  const activeRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    activeRef.current?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [viewPage]);

  const list = Array.from({ length: pageCount }, (_, i) => i + 1);

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between px-1">
        <span className="text-xs font-semibold text-fg">Trang</span>
        <span className="text-xs text-fg-muted">{pageCount} trang</span>
      </div>
      <div
        role="list"
        aria-label="Danh sách trang tài liệu"
        className="flex gap-1.5 overflow-x-auto pb-1 lg:grid lg:grid-cols-2 lg:gap-1.5 lg:overflow-x-visible lg:pb-0"
      >
        {list.map((page) => {
          const inRange = page >= pages.pageStart && page <= pages.pageEnd;
          const active = page === viewPage;
          return (
            <button
              key={page}
              ref={active ? activeRef : undefined}
              type="button"
              role="listitem"
              aria-current={active ? "page" : undefined}
              onClick={() => onSelectPage(page)}
              className={`shrink-0 cursor-pointer rounded-lg border px-2.5 py-1.5 text-center text-sm transition-colors ${
                inRange
                  ? "border-brand-text/40 bg-brand-subtle font-semibold text-brand-text"
                  : "border-border bg-surface text-fg-secondary hover:bg-surface-muted hover:text-fg"
              } ${active ? "border-brand-text ring-2 ring-brand-text" : ""}`}
            >
              Trang {page}
            </button>
          );
        })}
      </div>
    </div>
  );
}
