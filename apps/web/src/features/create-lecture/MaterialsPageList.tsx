"use client";

/** Cột trái trang Tài liệu: ảnh thu nhỏ từng trang, tô nền khoảng đang chọn. */
import React, { useEffect, useRef } from "react";
import type { Material } from "@lecture/design-system";
import type { PageSelection } from "./page-range";
import { usePageThumbnails } from "./page-thumbnails";

export function MaterialsPageList({
  material,
  pages,
  viewPage,
  onSelectPage,
}: {
  material: Material;
  pages: PageSelection;
  viewPage: number;
  onSelectPage: (page: number) => void;
}) {
  const listRef = useRef<HTMLDivElement | null>(null);
  const activeRef = useRef<HTMLButtonElement | null>(null);
  const isPdf = /\.pdf$/i.test(material.filename);
  const { images, request } = usePageThumbnails(material.id, isPdf);

  // Trang ở ngoài khung nhìn thì đưa lên đầu cột, để thấy cả khoảng đang chọn phía dưới.
  useEffect(() => {
    const item = activeRef.current;
    if (!item) return;
    const column = item.closest("aside")?.getBoundingClientRect();
    const box = item.getBoundingClientRect();
    const hidden = column !== undefined && (box.bottom < column.top || box.top > column.bottom);
    const stacked = !window.matchMedia("(min-width: 1024px)").matches;
    item.scrollIntoView({ block: hidden && !stacked ? "start" : "nearest", inline: "nearest" });
  }, [viewPage]);

  useEffect(() => {
    const list = listRef.current;
    if (!list) return;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) request(Number((entry.target as HTMLElement).dataset.page));
        }
      },
      { rootMargin: "200px" }
    );
    list.querySelectorAll("[data-page]").forEach((item) => observer.observe(item));
    return () => observer.disconnect();
  }, [request, material.page_count]);

  return (
    <div
      ref={listRef}
      role="list"
      aria-label="Danh sách trang tài liệu"
      className="flex overflow-x-auto pb-1 lg:grid lg:grid-cols-2 lg:gap-y-1 lg:overflow-x-visible lg:pb-0"
    >
      {Array.from({ length: material.page_count }, (_, i) => i + 1).map((page) => {
        const inRange = page >= pages.pageStart && page <= pages.pageEnd;
        const active = page === viewPage;
        // Bo góc ở hai đầu mỗi hàng để khoảng đang chọn liền thành một dải.
        const opens = page === pages.pageStart || page % 2 === 1;
        const closes = page === pages.pageEnd || page % 2 === 0;
        const image = images[page];
        return (
          <div key={page} role="listitem" data-page={page} className="shrink-0">
            <button
              ref={active ? activeRef : undefined}
              type="button"
              aria-label={`Trang ${page}`}
              aria-current={active ? "page" : undefined}
              onClick={() => onSelectPage(page)}
              className={`group flex w-full scroll-my-3 cursor-pointer flex-col items-center gap-1 px-1.5 pt-2 pb-1 text-xs ${
                inRange
                  ? `bg-brand-subtle font-semibold text-brand-text ${opens ? "rounded-l-lg" : ""} ${closes ? "rounded-r-lg" : ""}`
                  : "text-fg-muted"
              }`}
            >
              <span
                className={`grid aspect-[3/4] w-[4.5rem] place-items-center overflow-hidden rounded-sm border bg-surface shadow-card transition-shadow lg:w-full ${
                  active
                    ? "border-brand-text ring-2 ring-brand-text"
                    : "border-border-strong group-hover:border-brand-text"
                }`}
              >
                {image && (
                  <img src={image} alt="" className="h-full w-full object-contain" draggable={false} />
                )}
              </span>
              {page}
            </button>
          </div>
        );
      })}
    </div>
  );
}
