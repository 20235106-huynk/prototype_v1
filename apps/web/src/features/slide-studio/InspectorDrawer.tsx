"use client";

/**
 * Bọc cột chỉnh sửa bên phải: hiện thành cột bình thường từ lg trở lên,
 * và thành tấm trượt từ dưới lên trên màn hình hẹp, để vẫn thấy slide phía trên. Chỉ vẽ children một lần.
 */
import React, { useEffect, useRef, useState } from "react";
import { Button } from "@/ui";

const DESKTOP_MEDIA_QUERY = "(min-width: 1024px)";

export interface InspectorDrawerProps {
  open: boolean;
  title?: string;
  triggerRef: React.RefObject<HTMLButtonElement | null>;
  onClose: () => void;
  /** Tắt Escape khi hộp thoại khác (như kho hình) đang mở phía trên. */
  escapeDisabled?: boolean;
  children: React.ReactNode;
}

export function InspectorDrawer({
  open,
  title = "Chỉnh sửa slide",
  triggerRef,
  onClose,
  escapeDisabled = false,
  children,
}: InspectorDrawerProps): React.JSX.Element {
  const [isDesktop, setIsDesktop] = useState(false);
  const panelRef = useRef<HTMLDivElement | null>(null);
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const mql = window.matchMedia(DESKTOP_MEDIA_QUERY);
    const update = (matches: boolean) => {
      setIsDesktop(matches);
      if (matches && open) {
        onCloseRef.current();
      }
    };
    update(mql.matches);
    const onChange = (e: MediaQueryListEvent) => update(e.matches);
    mql.addEventListener("change", onChange);
    return () => mql.removeEventListener("change", onChange);
  }, [open]);

  const isDrawerOpen = open && !isDesktop;

  function closeAndRestoreFocus() {
    onCloseRef.current();
    const trigger = triggerRef.current;
    if (trigger && trigger.isConnected) {
      window.requestAnimationFrame(() => {
        if (trigger.isConnected) trigger.focus();
      });
    }
  }

  useEffect(() => {
    if (!isDrawerOpen) return;
    const target = closeButtonRef.current ?? panelRef.current;
    target?.focus();
  }, [isDrawerOpen]);

  useEffect(() => {
    if (!isDrawerOpen || escapeDisabled) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      const otherModalOpen = Array.from(
        document.querySelectorAll('[role="dialog"][aria-modal="true"]')
      ).some((el) => el !== panelRef.current);
      if (otherModalOpen) return;
      e.preventDefault();
      closeAndRestoreFocus();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isDrawerOpen, escapeDisabled, triggerRef]);

  return (
    <div
      className={
        isDrawerOpen
          ? "fixed inset-0 z-40 flex flex-col justify-end bg-black/30 lg:static lg:inset-auto lg:z-auto lg:block lg:bg-transparent lg:backdrop-blur-none"
          : "hidden lg:block"
      }
      onClick={(e) => {
        if (isDrawerOpen && e.target === e.currentTarget) {
          closeAndRestoreFocus();
        }
      }}
    >
      <div
        ref={panelRef}
        tabIndex={isDrawerOpen ? -1 : undefined}
        role={isDrawerOpen ? "dialog" : undefined}
        aria-modal={isDrawerOpen ? true : undefined}
        aria-label={isDrawerOpen ? title : undefined}
        className={
          isDrawerOpen
            ? "mx-auto flex max-h-[70dvh] w-full max-w-2xl flex-col rounded-t-2xl bg-surface shadow-floating outline-none lg:block lg:max-h-none lg:max-w-none lg:rounded-none lg:bg-transparent lg:shadow-none"
            : "min-w-0"
        }
      >
        {isDrawerOpen && (
          <div className="flex shrink-0 items-center justify-between border-b border-border px-4 py-3 lg:hidden">
            <h2 className="text-sm font-semibold text-fg">{title}</h2>
            <Button
              ref={closeButtonRef}
              type="button"
              variant="ghost"
              size="sm"
              onClick={closeAndRestoreFocus}
            >
              Đóng
            </Button>
          </div>
        )}
        <div className={isDrawerOpen ? "min-w-0 flex-1 overflow-y-auto p-4 pb-[max(1rem,env(safe-area-inset-bottom))] lg:overflow-visible lg:p-0" : "min-w-0"}>
          {children}
        </div>
      </div>
    </div>
  );
}
