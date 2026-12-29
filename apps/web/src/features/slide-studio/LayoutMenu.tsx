"use client";

/** Nút Bố cục: mở lưới tám hình minh họa để chọn. */
import React from "react";
import { createPortal } from "react-dom";
import { SLIDE_LAYOUT_META, type SlideLayout } from "@lecture/design-system";
import { Button } from "@/ui";
import { useFloatingMenu } from "@/ui/use-floating-menu";

export interface LayoutMenuProps {
  value: SlideLayout;
  disabled?: boolean;
  onSelect: (layout: SlideLayout) => void;
}

const LAYOUTS = Object.keys(SLIDE_LAYOUT_META) as SlideLayout[];
/** Khớp với grid-cols-4 bên dưới. */
const COLUMNS = 4;

function LayoutThumbnail({ layout }: { layout: SlideLayout }) {
  return (
    <svg
      className="aspect-video w-full"
      viewBox="0 0 64 36"
      fill="none"
      aria-hidden="true"
    >
      <rect
        x="1"
        y="1"
        width="62"
        height="34"
        rx="3"
        stroke="currentColor"
        strokeOpacity="0.25"
        strokeWidth="1.5"
      />
      {layout === "title" && (
        <>
          <rect x="14" y="12" width="36" height="4.5" rx="1.5" fill="currentColor" fillOpacity="0.85" />
          <rect x="20" y="20" width="24" height="2.5" rx="1" fill="currentColor" fillOpacity="0.4" />
        </>
      )}
      {layout === "bullets" && (
        <>
          <rect x="6" y="5" width="26" height="3.5" rx="1" fill="currentColor" fillOpacity="0.85" />
          <circle cx="8" cy="14" r="1.3" fill="currentColor" fillOpacity="0.7" />
          <rect x="12" y="13" width="42" height="2" rx="1" fill="currentColor" fillOpacity="0.45" />
          <circle cx="8" cy="20" r="1.3" fill="currentColor" fillOpacity="0.7" />
          <rect x="12" y="19" width="36" height="2" rx="1" fill="currentColor" fillOpacity="0.45" />
          <circle cx="8" cy="26" r="1.3" fill="currentColor" fillOpacity="0.7" />
          <rect x="12" y="25" width="40" height="2" rx="1" fill="currentColor" fillOpacity="0.45" />
        </>
      )}
      {layout === "two_column" && (
        <>
          <rect x="6" y="5" width="26" height="3.5" rx="1" fill="currentColor" fillOpacity="0.85" />
          <rect x="6" y="12" width="24" height="18" rx="2" fill="currentColor" fillOpacity="0.12" />
          <rect x="9" y="15" width="16" height="2" rx="1" fill="currentColor" fillOpacity="0.55" />
          <rect x="9" y="20" width="18" height="2" rx="1" fill="currentColor" fillOpacity="0.4" />
          <rect x="9" y="25" width="14" height="2" rx="1" fill="currentColor" fillOpacity="0.4" />
          <rect x="34" y="12" width="24" height="18" rx="2" fill="currentColor" fillOpacity="0.12" />
          <rect x="37" y="15" width="16" height="2" rx="1" fill="currentColor" fillOpacity="0.55" />
          <rect x="37" y="20" width="18" height="2" rx="1" fill="currentColor" fillOpacity="0.4" />
          <rect x="37" y="25" width="14" height="2" rx="1" fill="currentColor" fillOpacity="0.4" />
        </>
      )}
      {layout === "image_split" && (
        <>
          <rect x="6" y="5" width="26" height="3.5" rx="1" fill="currentColor" fillOpacity="0.85" />
          <rect x="6" y="13" width="23" height="2" rx="1" fill="currentColor" fillOpacity="0.5" />
          <rect x="6" y="18" width="20" height="2" rx="1" fill="currentColor" fillOpacity="0.4" />
          <rect x="6" y="23" width="22" height="2" rx="1" fill="currentColor" fillOpacity="0.4" />
          <rect x="33" y="11" width="25" height="19" rx="2" fill="currentColor" fillOpacity="0.15" />
          <circle cx="40" cy="17" r="2" fill="currentColor" fillOpacity="0.45" />
          <path d="M35 28L42 21L47 25L51 22L56 28H35Z" fill="currentColor" fillOpacity="0.45" />
        </>
      )}
      {layout === "visual_focus" && (
        <>
          <rect x="6" y="5" width="24" height="3.5" rx="1" fill="currentColor" fillOpacity="0.85" />
          <rect x="10" y="11" width="44" height="20" rx="2" fill="currentColor" fillOpacity="0.15" />
          <circle cx="20" cy="18" r="2.2" fill="currentColor" fillOpacity="0.45" />
          <path d="M14 29L24 20L32 26L40 19L50 29H14Z" fill="currentColor" fillOpacity="0.45" />
        </>
      )}
      {layout === "formula_walkthrough" && (
        <>
          <rect x="6" y="5" width="26" height="3.5" rx="1" fill="currentColor" fillOpacity="0.85" />
          <rect x="10" y="11" width="44" height="10" rx="2" fill="currentColor" fillOpacity="0.15" />
          <rect x="20" y="14.5" width="24" height="3" rx="1" fill="currentColor" fillOpacity="0.75" />
          <rect x="10" y="24" width="38" height="2" rx="1" fill="currentColor" fillOpacity="0.45" />
          <rect x="10" y="28" width="30" height="2" rx="1" fill="currentColor" fillOpacity="0.35" />
        </>
      )}
      {layout === "code_walkthrough" && (
        <>
          <rect x="6" y="5" width="24" height="3.5" rx="1" fill="currentColor" fillOpacity="0.85" />
          <rect x="6" y="11" width="52" height="19" rx="2" fill="currentColor" fillOpacity="0.15" />
          <rect x="10" y="14" width="18" height="2" rx="1" fill="currentColor" fillOpacity="0.65" />
          <rect x="14" y="18.5" width="28" height="2" rx="1" fill="currentColor" fillOpacity="0.45" />
          <rect x="14" y="23" width="22" height="2" rx="1" fill="currentColor" fillOpacity="0.45" />
        </>
      )}
      {layout === "summary" && (
        <>
          <rect x="6" y="5" width="24" height="3.5" rx="1" fill="currentColor" fillOpacity="0.85" />
          <rect x="6" y="12" width="52" height="4.5" rx="1.5" fill="currentColor" fillOpacity="0.18" />
          <rect x="6" y="18.5" width="52" height="4.5" rx="1.5" fill="currentColor" fillOpacity="0.18" />
          <rect x="6" y="25" width="52" height="4.5" rx="1.5" fill="currentColor" fillOpacity="0.18" />
        </>
      )}
    </svg>
  );
}

export function LayoutMenu({
  value,
  disabled = false,
  onSelect,
}: LayoutMenuProps): React.JSX.Element {
  const {
    open,
    setOpen,
    close,
    rootRef,
    triggerRef,
    menuRef,
    menuId,
    getItems,
    handleDismissKey,
  } = useFloatingMenu({ layoutKey: LAYOUTS.length });

  const isOpen = open && !disabled;

  const handleKeyDown = (event: React.KeyboardEvent) => {
    if (handleDismissKey(event)) return;
    const all = getItems();
    if (all.length === 0) return;
    const current = Math.max(0, all.indexOf(document.activeElement as HTMLButtonElement));
    const next = {
      ArrowRight: (current + 1) % all.length,
      ArrowLeft: (current - 1 + all.length) % all.length,
      ArrowDown: (current + COLUMNS) % all.length,
      ArrowUp: (current - COLUMNS + all.length) % all.length,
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
        disabled={disabled}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        aria-controls={isOpen ? menuId : undefined}
        onClick={() => setOpen((prev) => !prev)}
      >
        Bố cục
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

      {isOpen &&
        createPortal(
          <div
            ref={menuRef}
            id={menuId}
            role="menu"
            aria-label="Bố cục"
            onKeyDown={handleKeyDown}
            className="fixed z-40 grid w-[min(26rem,calc(100vw-2rem))] grid-cols-4 gap-1.5 overflow-y-auto sm:gap-2 rounded-xl border border-border bg-surface p-2 shadow-floating sm:p-2.5"
          >
            {LAYOUTS.map((layout) => {
              const selected = layout === value;
              return (
                <button
                  key={layout}
                  type="button"
                  role="menuitemradio"
                  aria-checked={selected}
                  tabIndex={-1}
                  onClick={() => {
                    close();
                    onSelect(layout);
                  }}
                  className={`flex cursor-pointer flex-col items-center rounded-lg border p-1 text-center sm:p-2 outline-none transition-colors focus-visible:ring-2 focus-visible:ring-brand-text/60 ${
                    selected
                      ? "border-brand-text bg-brand-subtle text-brand-text"
                      : "border-border bg-surface text-fg-secondary hover:bg-surface-muted"
                  }`}
                >
                  <LayoutThumbnail layout={layout} />
                  <span className="mt-1 block text-[11px] font-medium text-fg sm:text-xs">
                    {SLIDE_LAYOUT_META[layout].label}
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
