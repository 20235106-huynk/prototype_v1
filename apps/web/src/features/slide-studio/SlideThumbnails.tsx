"use client";

/** Cột hình thu nhỏ bên trái (dải ngang trên màn hình hẹp), hỗ trợ kéo thả và bàn phím. */
import React, { useLayoutEffect, useRef, useState } from "react";
import {
  ResponsiveSlideViewport,
  type SlideCanvasProps,
  type SlideDeckSpec,
  type SlideSpec,
} from "@lecture/design-system";

type FocusControl = "select" | "up" | "down";

type SlideThumbnailDeck = Pick<
  SlideDeckSpec,
  "deck_title" | "pedagogical_framework" | "theme" | "background_motif"
>;

interface SlideThumbnailPreviewProps {
  slide: SlideSpec;
  deck: SlideThumbnailDeck;
  totalSlides: number;
  showCitations: boolean;
  renderImage?: SlideCanvasProps["renderImage"];
  renderFormulaHtml?: SlideCanvasProps["renderFormulaHtml"];
}

/** Chỉ vẽ lại hình thu nhỏ khi dữ liệu hiển thị của chính slide đó thay đổi. */
function areThumbnailPreviewPropsEqual(
  prev: SlideThumbnailPreviewProps,
  next: SlideThumbnailPreviewProps,
): boolean {
  return (
    prev.slide === next.slide &&
    prev.deck.theme === next.deck.theme &&
    prev.deck.deck_title === next.deck.deck_title &&
    prev.deck.pedagogical_framework === next.deck.pedagogical_framework &&
    prev.deck.background_motif === next.deck.background_motif &&
    prev.totalSlides === next.totalSlides &&
    prev.showCitations === next.showCitations &&
    prev.renderImage === next.renderImage &&
    prev.renderFormulaHtml === next.renderFormulaHtml
  );
}

const SlideThumbnailPreview = React.memo(function SlideThumbnailPreview({
  slide,
  deck,
  totalSlides,
  showCitations,
  renderImage,
  renderFormulaHtml,
}: SlideThumbnailPreviewProps): React.JSX.Element {
  return (
    <ResponsiveSlideViewport
      slide={slide}
      deck={deck}
      totalSlides={totalSlides}
      showCitations={showCitations}
      renderImage={renderImage}
      renderFormulaHtml={renderFormulaHtml}
      className="border border-border/70"
    />
  );
}, areThumbnailPreviewPropsEqual);

export interface SlideThumbnailsProps {
  slides: SlideSpec[];
  deck: SlideThumbnailDeck;
  selectedIndex: number;
  locked: boolean;
  isSlideLocked: (slideId: string) => boolean;
  showCitations: boolean;
  renderImage?: SlideCanvasProps["renderImage"];
  renderFormulaHtml?: SlideCanvasProps["renderFormulaHtml"];
  onSelect: (slideId: string, index: number) => void;
  onMoveTo: (fromIndex: number, toIndex: number) => void;
}

export function SlideThumbnails({
  slides,
  deck,
  selectedIndex,
  locked,
  isSlideLocked,
  showCitations,
  renderImage,
  renderFormulaHtml,
  onSelect,
  onMoveTo,
}: SlideThumbnailsProps): React.JSX.Element {
  const [dragIndex, setDragIndex] = useState<number | null>(null);
  const [dropIndex, setDropIndex] = useState<number | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const controlRefs = useRef<Map<string, HTMLButtonElement>>(new Map());
  const pendingFocusRef = useRef<{ slideId: string; control: FocusControl } | null>(null);

  function setControlRef(slideId: string, control: FocusControl) {
    const key = `${slideId}:${control}`;
    return (el: HTMLButtonElement | null) => {
      if (el) {
        controlRefs.current.set(key, el);
      } else {
        controlRefs.current.delete(key);
      }
    };
  }

  // Giữ con trỏ trên nút của slide vừa đổi chỗ sau khi React sắp lại DOM.
  useLayoutEffect(() => {
    const pending = pendingFocusRef.current;
    if (!pending) return;
    pendingFocusRef.current = null;

    const target = controlRefs.current.get(`${pending.slideId}:${pending.control}`);
    if (target && !target.disabled) {
      target.focus();
      return;
    }
    const fallback = controlRefs.current.get(`${pending.slideId}:select`);
    if (fallback && !fallback.disabled) {
      fallback.focus();
    }
  }, [slides]);

  function performMove(fromIndex: number, toIndex: number, focusControl?: FocusControl) {
    if (locked || fromIndex === toIndex) return;
    if (!Number.isInteger(fromIndex) || !Number.isInteger(toIndex)) return;
    if (fromIndex < 0 || fromIndex >= slides.length || toIndex < 0 || toIndex >= slides.length) {
      return;
    }
    const movedSlide = slides[fromIndex];
    pendingFocusRef.current =
      movedSlide && focusControl ? { slideId: movedSlide.slide_id, control: focusControl } : null;
    onMoveTo(fromIndex, toIndex);
    setAnnouncement(`Đã chuyển Slide ${fromIndex + 1} sang vị trí ${toIndex + 1}.`);
  }

  function handleKeyDown(e: React.KeyboardEvent, idx: number) {
    if (locked || !e.altKey) return;
    if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
      if (idx > 0) {
        e.preventDefault();
        performMove(idx, idx - 1, "select");
      }
    } else if (e.key === "ArrowDown" || e.key === "ArrowRight") {
      if (idx < slides.length - 1) {
        e.preventDefault();
        performMove(idx, idx + 1, "select");
      }
    }
  }

  return (
    <div className="min-w-0 max-w-full">
      <div role="status" aria-live="polite" className="sr-only">
        {announcement}
      </div>
      <div
        role="list"
        aria-label="Danh sách slide"
        className="flex flex-row gap-2 overflow-x-auto pb-2 lg:max-h-[75vh] lg:flex-col lg:overflow-x-visible lg:overflow-y-auto lg:pb-0 lg:pr-1"
      >
        {slides.map((s, idx) => {
          const isSelected = idx === selectedIndex;
          const slideLocked = isSlideLocked(s.slide_id);
          const needsReview = s.grounding_status === "needs_review" && !s.teacher_reviewed;
          const isDropTarget = dropIndex === idx && dragIndex !== null && dragIndex !== idx;

          return (
            <div
              key={s.slide_id}
              role="listitem"
              draggable={!locked}
              onDragStart={(e) => {
                if (locked) return;
                setDragIndex(idx);
                e.dataTransfer.effectAllowed = "move";
                e.dataTransfer.setData("text/plain", String(idx));
              }}
              onDragOver={(e) => {
                if (locked || dragIndex === null) return;
                e.preventDefault();
                e.dataTransfer.dropEffect = "move";
                if (dropIndex !== idx) setDropIndex(idx);
              }}
              onDragLeave={() => {
                if (dropIndex === idx) setDropIndex(null);
              }}
              onDrop={(e) => {
                e.preventDefault();
                if (locked) return;
                const raw = e.dataTransfer.getData("text/plain");
                const from = dragIndex ?? (raw !== "" ? Number(raw) : Number.NaN);
                setDragIndex(null);
                setDropIndex(null);
                if (Number.isInteger(from) && from !== idx) {
                  performMove(from, idx);
                }
              }}
              onDragEnd={() => {
                setDragIndex(null);
                setDropIndex(null);
              }}
              className={`group flex w-40 shrink-0 flex-col rounded-xl border transition-colors lg:w-full ${
                isSelected
                  ? "border-brand bg-brand-subtle"
                  : "border-border bg-surface-elevated hover:border-border-strong"
              } ${isDropTarget ? "ring-2 ring-brand" : ""} ${
                dragIndex === idx ? "opacity-60" : ""
              }`}
            >
              <div className="relative flex flex-1 flex-col">
                <div
                  data-slide-thumbnail={s.slide_id}
                  aria-hidden="true"
                  inert
                  className="pointer-events-none select-none p-1.5 pb-0"
                >
                  <SlideThumbnailPreview
                    slide={s}
                    deck={deck}
                    totalSlides={slides.length}
                    showCitations={showCitations}
                    renderImage={renderImage}
                    renderFormulaHtml={renderFormulaHtml}
                  />
                </div>
                <button
                  ref={setControlRef(s.slide_id, "select")}
                  type="button"
                  aria-current={isSelected ? "true" : undefined}
                  onClick={() => onSelect(s.slide_id, idx)}
                  onKeyDown={(e) => handleKeyDown(e, idx)}
                  className="min-w-0 flex-1 cursor-pointer rounded-t-xl px-2.5 py-2 text-left before:absolute before:inset-0 before:content-[''] focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
                >
                  <span
                    className={`block truncate text-xs font-semibold ${
                      isSelected ? "text-brand-text" : "text-fg"
                    }`}
                  >
                    Slide {s.slide_number}
                    {slideLocked && " · đang xử lý"}
                    {needsReview && " · cần kiểm tra"}
                  </span>
                  <span className="mt-0.5 block truncate text-[11px] text-fg-muted">
                    {s.title || "Chưa có tiêu đề"}
                  </span>
                </button>
              </div>
              <div className="flex items-center justify-end gap-1 border-t border-border/60 px-1.5 py-1">
                <button
                  ref={setControlRef(s.slide_id, "up")}
                  type="button"
                  disabled={locked || idx === 0}
                  aria-label={`Đưa slide ${s.slide_number} lên trước`}
                  title="Đưa lên trước (Alt+↑)"
                  onClick={() => performMove(idx, idx - 1, "up")}
                  className="cursor-pointer rounded px-1.5 py-0.5 text-[11px] text-fg-muted hover:bg-surface-muted hover:text-fg disabled:cursor-not-allowed disabled:opacity-40"
                >
                  ↑
                </button>
                <button
                  ref={setControlRef(s.slide_id, "down")}
                  type="button"
                  disabled={locked || idx === slides.length - 1}
                  aria-label={`Đưa slide ${s.slide_number} xuống sau`}
                  title="Đưa xuống sau (Alt+↓)"
                  onClick={() => performMove(idx, idx + 1, "down")}
                  className="cursor-pointer rounded px-1.5 py-0.5 text-[11px] text-fg-muted hover:bg-surface-muted hover:text-fg disabled:cursor-not-allowed disabled:opacity-40"
                >
                  ↓
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
