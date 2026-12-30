"use client";

import React, { useEffect, useId, useRef, useState } from "react";

const LIST = "min-w-0 border-b border-border bg-surface p-3 lg:w-52 lg:shrink-0 lg:border-b-0 lg:border-r";

// Màn hình hẹp: phần chỉnh thường là ngăn kéo tự phủ màn hình, nên cột này không có lề riêng.
const SETTINGS =
  "min-w-0 bg-surface lg:w-72 lg:shrink-0 lg:border-l lg:border-border lg:p-4 xl:w-[22rem]";
const SETTINGS_WIDE =
  "min-w-0 bg-surface p-3 sm:p-4 lg:w-[36rem] lg:shrink-0 lg:border-l lg:border-border lg:px-5 lg:py-3.5 xl:w-[42rem]";

// Thanh trên cùng cao 61px từ cỡ lg.
const STICKY_SIDE = "lg:sticky lg:top-[61px] lg:h-[calc(100dvh-61px)] lg:overflow-y-auto";
const FITTED_SIDE = "lg:min-h-0 lg:overflow-y-auto";

type Side = "left" | "right";

/** Nhớ cột đang đóng hay mở trên trình duyệt này, dùng chung cho mọi màn hình. */
function useSideOpen(side: Side) {
  const key = `lecture-column-${side}`;
  const [open, setOpen] = useState(() => {
    try {
      return typeof window === "undefined" || localStorage.getItem(key) !== "closed";
    } catch {
      return true;
    }
  });
  const change = (next: boolean) => {
    setOpen(next);
    try {
      localStorage.setItem(key, next ? "open" : "closed");
    } catch {
      // Trình duyệt chặn lưu thì cột vẫn đóng mở được, chỉ không nhớ cho lần sau.
    }
  };
  return { open, change, toggle: () => change(!open) };
}

/** Tay nắm ở mép cột giữa, luôn nằm giữa chiều cao cửa sổ kể cả khi trang cuộn. */
function ColumnToggle({
  side,
  open,
  controls,
  onToggle,
}: {
  side: Side;
  open: boolean;
  controls: string;
  onToggle: () => void;
}) {
  const label = `${open ? "Ẩn" : "Hiện"} cột bên ${side === "left" ? "trái" : "phải"}`;
  const pointsLeft = (side === "left") === open;

  return (
    <div
      className={`pointer-events-none absolute inset-y-0 z-20 hidden lg:block ${
        side === "left" ? "left-0" : "right-0"
      }`}
    >
      <button
        type="button"
        aria-label={label}
        title={label}
        aria-expanded={open}
        aria-controls={controls}
        onClick={onToggle}
        className={`pointer-events-auto sticky top-[calc(50dvh-1.5rem)] flex h-12 w-4 cursor-pointer items-center justify-center border border-border bg-surface text-fg-muted transition-colors hover:bg-surface-muted hover:text-fg focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-text ${
          side === "left" ? "rounded-r-lg border-l-0" : "rounded-l-lg border-r-0"
        }`}
      >
        <svg className="h-3 w-3" viewBox="0 0 12 12" fill="none" aria-hidden="true">
          <path
            d={pointsLeft ? "M7.5 2.5 4 6l3.5 3.5" : "M4.5 2.5 8 6 4.5 9.5"}
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </button>
    </div>
  );
}

/**
 * Khung cột chung của màn hình Slide, Lời đọc và Video: danh sách (có thể không có), nội dung,
 * phần chỉnh. Từ cỡ lg, hai cột bên cùng kích thước và cùng trạng thái đóng mở ở mọi màn hình; màn hình hẹp thì xếp dọc và luôn hiện.
 * Mặc định trang cuộn theo cột giữa, hai cột bên đứng yên. `fit` thì từ cỡ lg khung lấp vừa phần
 * còn lại của cửa sổ và trang không cuộn (thẻ cha phải là cột flex có chiều cao cố định).
 */
export function EditorColumns({
  list,
  settings,
  fit = false,
  settingsWidth = "default",
  settingsRequest = 0,
  children,
}: {
  list?: React.ReactNode;
  settings: React.ReactNode;
  fit?: boolean;
  /** Trang Tài liệu cần cột phải rộng hơn để xếp gọn các ô cài đặt theo gói môn. */
  settingsWidth?: "default" | "wide";
  /** Tăng số này để mở cột phải khi nó đang đóng. */
  settingsRequest?: number;
  children: React.ReactNode;
}) {
  const id = useId();
  const left = useSideOpen("left");
  const right = useSideOpen("right");
  const side = fit ? FITTED_SIDE : STICKY_SIDE;
  const settingsClass = settingsWidth === "wide" ? SETTINGS_WIDE : SETTINGS;

  const openSettings = useRef(right.change);
  openSettings.current = right.change;
  useEffect(() => {
    if (settingsRequest > 0) openSettings.current(true);
  }, [settingsRequest]);

  return (
    <div className={`grid lg:flex ${fit ? "lg:min-h-0 lg:flex-1" : ""}`}>
      {list && (
        <aside id={`${id}-left`} className={`${LIST} ${side} ${left.open ? "" : "lg:hidden"}`}>
          {list}
        </aside>
      )}
      <div className={`relative flex min-w-0 flex-col lg:flex-1 ${fit ? "lg:min-h-0" : ""}`}>
        {list && (
          <ColumnToggle
            side="left"
            open={left.open}
            controls={`${id}-left`}
            onToggle={left.toggle}
          />
        )}
        <div
          className={`flex min-w-0 flex-col gap-3 p-3 sm:p-4 lg:px-6 ${
            fit ? "lg:min-h-0 lg:flex-1 lg:overflow-y-auto" : ""
          }`}
        >
          {children}
        </div>
        <ColumnToggle
          side="right"
          open={right.open}
          controls={`${id}-right`}
          onToggle={right.toggle}
        />
      </div>
      <aside
        id={`${id}-right`}
        className={`${settingsClass} ${side} ${right.open ? "" : "lg:hidden"}`}
      >
        {settings}
      </aside>
    </div>
  );
}
