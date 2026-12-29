"use client";

/** Nút mở danh sách các việc ít dùng của cùng một đối tượng (một slide, cả bộ slide...). */
import React, { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { Button } from "./Button";

/** Khoảng cách tối thiểu tới mép màn hình, tính bằng px. */
const EDGE_GAP = 8;

export interface ActionMenuItem {
  label: string;
  onSelect: () => void;
  disabled?: boolean;
  /** Dòng nhỏ dưới tên: hệ quả của việc này, hoặc lý do chưa bấm được. */
  hint?: string;
  danger?: boolean;
  /** Có giá trị thì mục này là một lựa chọn trong nhóm, true là đang được chọn. */
  checked?: boolean;
}

export function ActionMenu({
  label,
  items,
  align = "left",
  compact = false,
}: {
  /** Nói rõ các việc bên trong tác động lên cái gì. */
  label: string;
  items: readonly ActionMenuItem[];
  align?: "left" | "right";
  /** Nút chỉ hiện dấu ba chấm, label thành tên đọc và chú thích. */
  compact?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);
  const menuId = useId();

  const menuItems = () =>
    Array.from(menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]') ?? []);

  const close = () => {
    setOpen(false);
    triggerRef.current?.focus();
  };

  // Nút nằm sát mép màn hình hẹp thì kéo danh sách vào trong cho khỏi tràn ngang.
  useLayoutEffect(() => {
    const menu = menuRef.current;
    if (!open || !menu) return;
    const { left, right } = menu.getBoundingClientRect();
    const overflowRight = right - (document.documentElement.clientWidth - EDGE_GAP);
    if (overflowRight > 0) menu.style.transform = `translateX(${-overflowRight}px)`;
    else if (left < EDGE_GAP) menu.style.transform = `translateX(${EDGE_GAP - left}px)`;
  }, [open]);

  useEffect(() => {
    if (!open) return;
    menuRef.current?.querySelector<HTMLButtonElement>('[role="menuitem"]')?.focus();
    const onPointerDown = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [open]);

  const handleKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      close();
      return;
    }
    if (event.key === "Tab") {
      setOpen(false);
      return;
    }
    const all = menuItems();
    const current = all.indexOf(document.activeElement as HTMLButtonElement);
    const next = {
      ArrowDown: (current + 1) % all.length,
      ArrowUp: (current - 1 + all.length) % all.length,
      Home: 0,
      End: all.length - 1,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    all[next]?.focus();
  };

  return (
    <div ref={rootRef} className="relative">
      <Button
        ref={triggerRef}
        type="button"
        size="sm"
        variant="secondary"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => setOpen((value) => !value)}
      >
        {label}
        <svg
          className="h-3 w-3"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="m6 9 6 6 6-6" />
        </svg>
      </Button>
      {open && (
        <div
          ref={menuRef}
          id={menuId}
          role="menu"
          aria-label={label}
          onKeyDown={handleKeyDown}
          className={`absolute top-full z-20 mt-1 w-64 max-w-[calc(100vw-2rem)] rounded-xl border border-border bg-surface p-1.5 shadow-floating ${
            align === "right" ? "right-0" : "left-0"
          }`}
        >
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              role="menuitem"
              tabIndex={-1}
              // Vẫn đưa con trỏ tới được để đọc lý do chưa bấm được.
              aria-disabled={item.disabled || undefined}
              onClick={() => {
                if (item.disabled) return;
                close();
                item.onSelect();
              }}
              className={`block w-full rounded-lg px-3 py-2 text-left text-sm outline-none focus-visible:ring-2 focus-visible:ring-brand-text/60 ${
                item.disabled
                  ? "cursor-not-allowed opacity-50"
                  : "cursor-pointer hover:bg-surface-muted"
              } ${item.danger ? "text-danger" : "text-fg"}`}
            >
              {item.label}
              {item.hint && <span className="mt-0.5 block text-xs text-fg-muted">{item.hint}</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
