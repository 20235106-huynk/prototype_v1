"use client";

/** Nút mở danh sách các việc ít dùng của cùng một đối tượng (một slide, cả bộ slide...). */
import React, { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Button } from "./Button";
import { placeMenu } from "./menu-position";

const ITEM_SELECTOR = '[role="menuitem"], [role="menuitemradio"]';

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
    Array.from(menuRef.current?.querySelectorAll<HTMLButtonElement>(ITEM_SELECTOR) ?? []);

  const close = () => {
    setOpen(false);
    triggerRef.current?.focus();
  };

  // Đặt vị trí fixed theo trigger và viewport để không bị cột có overflow cắt mất.
  useLayoutEffect(() => {
    const trigger = triggerRef.current;
    const menu = menuRef.current;
    if (!open || !trigger || !menu) return;
    menu.style.maxHeight = "";
    const pos = placeMenu({
      trigger: trigger.getBoundingClientRect(),
      menu: menu.getBoundingClientRect(),
      viewport: {
        width: document.documentElement.clientWidth,
        height: document.documentElement.clientHeight,
      },
      align,
    });
    menu.style.left = `${pos.left}px`;
    menu.style.top = `${pos.top}px`;
    menu.style.maxHeight = `${pos.maxHeight}px`;
  }, [open, align, items.length]);

  useEffect(() => {
    if (!open) return;
    const menu = menuRef.current;
    const chosen = menu?.querySelector<HTMLButtonElement>('[aria-checked="true"]');
    (chosen ?? menu?.querySelector<HTMLButtonElement>(ITEM_SELECTOR))?.focus();
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node;
      if (!rootRef.current?.contains(target) && !menuRef.current?.contains(target)) setOpen(false);
    };
    const onScroll = (event: Event) => {
      const target = event.target;
      if (menuRef.current && target instanceof Node && menuRef.current.contains(target)) {
        return;
      }
      setOpen(false);
    };
    const onResize = () => setOpen(false);
    document.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("scroll", onScroll, true);
    window.addEventListener("resize", onResize);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", onResize);
    };
  }, [open]);

  const handleKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      close();
      return;
    }
    if (event.key === "Tab") {
      // Danh sách nằm cuối trang, về lại nút để Tab đi tiếp đúng chỗ.
      close();
      return;
    }
    const all = menuItems();
    if (all.length === 0) return;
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

  const hasRadio = items.some((item) => item.checked !== undefined);

  return (
    <div ref={rootRef} className="relative">
      <Button
        ref={triggerRef}
        type="button"
        size="sm"
        variant="secondary"
        aria-label={compact ? label : undefined}
        title={compact ? label : undefined}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        className={compact ? "h-7 w-7 p-0!" : undefined}
        onClick={() => setOpen((value) => !value)}
      >
        {compact ? (
          <svg
            className="h-4 w-4 shrink-0"
            viewBox="0 0 24 24"
            fill="currentColor"
            aria-hidden="true"
          >
            <circle cx="5" cy="12" r="1.75" />
            <circle cx="12" cy="12" r="1.75" />
            <circle cx="19" cy="12" r="1.75" />
          </svg>
        ) : (
          <>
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
          </>
        )}
      </Button>
      {/* Vẽ ở cuối trang để cột bên và các lớp nổi khác không đè lên. */}
      {open && createPortal(
        <div
          ref={menuRef}
          id={menuId}
          role="menu"
          aria-label={label}
          onKeyDown={handleKeyDown}
          className="fixed z-40 w-64 max-w-[calc(100vw-2rem)] overflow-y-auto rounded-xl border border-border bg-surface p-1.5 shadow-floating"
        >
          {items.map((item) => {
            const isRadio = item.checked !== undefined;
            return (
              <button
                key={item.label}
                type="button"
                role={isRadio ? "menuitemradio" : "menuitem"}
                aria-checked={isRadio ? item.checked : undefined}
                tabIndex={-1}
                // Vẫn đưa con trỏ tới được để đọc lý do chưa bấm được.
                aria-disabled={item.disabled || undefined}
                onClick={() => {
                  if (item.disabled) return;
                  close();
                  item.onSelect();
                }}
                className={`flex w-full items-start gap-2 rounded-lg px-3 py-2 text-left text-sm outline-none focus-visible:ring-2 focus-visible:ring-brand-text/60 ${
                  item.disabled
                    ? "cursor-not-allowed opacity-50"
                    : "cursor-pointer hover:bg-surface-muted"
                } ${item.danger ? "text-danger" : "text-fg"}`}
              >
                {hasRadio && (
                  <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center" aria-hidden="true">
                    {item.checked && (
                      <svg
                        className="h-3.5 w-3.5"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2.5"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      >
                        <path d="M20 6 9 17l-5-5" />
                      </svg>
                    )}
                  </span>
                )}
                <span className="min-w-0 flex-1">
                  {item.label}
                  {item.hint && (
                    <span className="mt-0.5 block text-xs text-fg-muted">{item.hint}</span>
                  )}
                </span>
              </button>
            );
          })}
        </div>,
        document.body
      )}
    </div>
  );
}
