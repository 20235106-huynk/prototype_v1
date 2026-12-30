"use client";

/** Thông báo ngắn nổi ở cuối màn hình, kèm một việc làm được ngay. */
import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

export interface ToastProps {
  message: string;
  actionLabel: string;
  onAction: () => void;
  onClose: () => void;
}

const AUTO_CLOSE_MS = 8000;

export function Toast({
  message,
  actionLabel,
  onAction,
  onClose,
}: ToastProps): React.JSX.Element | null {
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  const remainingRef = useRef(AUTO_CLOSE_MS);
  const startedAtRef = useRef<number | null>(null);
  const paused = hovered || focused;

  useEffect(() => {
    if (paused) {
      if (startedAtRef.current !== null) {
        remainingRef.current = Math.max(0, remainingRef.current - (Date.now() - startedAtRef.current));
        startedAtRef.current = null;
      }
      return;
    }

    startedAtRef.current = Date.now();
    const timer = window.setTimeout(() => {
      onCloseRef.current();
    }, remainingRef.current);

    return () => {
      window.clearTimeout(timer);
      if (startedAtRef.current !== null) {
        remainingRef.current = Math.max(0, remainingRef.current - (Date.now() - startedAtRef.current));
        startedAtRef.current = null;
      }
    };
  }, [paused]);

  if (typeof document === "undefined") return null;

  return createPortal(
    <div
      role="status"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      onFocus={() => setFocused(true)}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) {
          setFocused(false);
        }
      }}
      className="fixed bottom-4 left-1/2 z-40 flex w-max max-w-[calc(100vw-2rem)] -translate-x-1/2 items-center gap-3 rounded-xl bg-fg px-4 py-2.5 text-sm text-surface shadow-floating max-lg:bottom-20"
    >
      <span className="min-w-0 truncate">{message}</span>
      <button
        type="button"
        onClick={onAction}
        className="shrink-0 cursor-pointer rounded font-semibold underline underline-offset-2 hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-surface/60"
      >
        {actionLabel}
      </button>
      <button
        type="button"
        aria-label="Đóng thông báo"
        onClick={onClose}
        className="shrink-0 cursor-pointer rounded p-1 hover:opacity-80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-surface/60"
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
          <path d="M18 6 6 18" />
          <path d="m6 6 12 12" />
        </svg>
      </button>
    </div>,
    document.body
  );
}
