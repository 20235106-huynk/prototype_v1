"use client";

/** Cột hình thu nhỏ bên trái (dải ngang trên màn hình hẹp). Đổi thứ tự bằng kéo thả hoặc Alt + mũi tên. */
import React, { useLayoutEffect, useRef, useState } from "react";
import type { SlideCanvasProps, SlideSpec } from "@lecture/design-system";
import type { ActionMenuItem } from "@/ui";
import { SlideThumbnailPreview, type SlideThumbnailDeck } from "./SlideThumbnailPreview";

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
  /** Các việc của slide đang chọn, nằm trong nút ba chấm trên hình thu nhỏ. */
  actions?: readonly ActionMenuItem[];
  /** Thêm slide sau slide đang chọn. */
  onAdd?: () => void;
  /** Lý do chưa thêm được slide, có thì nút bị khóa. */
  addBlockedReason?: string | null;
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
  const buttonRefs = useRef<Map<string, HTMLButtonElement>>(new Map());
  const pendingFocusRef = useRef<string | null>(null);

  function setButtonRef(slideId: string) {
    return (el: HTMLButtonElement | null) => {
      if (el) {
        buttonRefs.current.set(slideId, el);
      } else {
        buttonRefs.current.delete(slideId);
      }
    };
  }

  // Giữ con trỏ trên slide vừa đổi chỗ sau khi React sắp lại DOM.
  useLayoutEffect(() => {
    const slideId = pendingFocusRef.current;
    if (!slideId) return;
    pendingFocusRef.current = null;
    buttonRefs.current.get(slideId)?.focus();
  }, [slides]);

  function performMove(fromIndex: number, toIndex: number, keepFocus = false) {
    if (locked || fromIndex === toIndex) return;
    if (!Number.isInteger(fromIndex) || !Number.isInteger(toIndex)) return;
    if (fromIndex < 0 || fromIndex >= slides.length || toIndex < 0 || toIndex >= slides.length) {
      return;
    }
    const movedSlide = slides[fromIndex];
    pendingFocusRef.current = movedSlide && keepFocus ? movedSlide.slide_id : null;
    onMoveTo(fromIndex, toIndex);
    setAnnouncement(`Đã chuyển Slide ${fromIndex + 1} sang vị trí ${toIndex + 1}.`);
  }

  function handleKeyDown(e: React.KeyboardEvent, idx: number) {
    if (locked || !e.altKey) return;
    if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
      if (idx > 0) {
        e.preventDefault();
        performMove(idx, idx - 1, true);
      }
    } else if (e.key === "ArrowDown" || e.key === "ArrowRight") {
      if (idx < slides.length - 1) {
        e.preventDefault();
        performMove(idx, idx + 1, true);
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
        className="flex flex-row gap-2 overflow-x-auto pb-1 lg:flex-col lg:overflow-x-visible lg:pb-0"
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
              className={`group flex w-28 shrink-0 sm:w-40 flex-col rounded-xl border transition-colors lg:w-full ${
                isSelected
                  ? "border-brand-text bg-brand-subtle"
                  : "border-border bg-surface-elevated hover:border-border-strong"
              } ${isDropTarget ? "ring-2 ring-brand-text" : ""} ${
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
                  ref={setButtonRef(s.slide_id)}
                  title="Kéo để đổi chỗ, hoặc bấm Alt + mũi tên"
                  type="button"
                  aria-current={isSelected ? "true" : undefined}
                  onClick={() => onSelect(s.slide_id, idx)}
                  onKeyDown={(e) => handleKeyDown(e, idx)}
                  className="min-w-0 flex-1 cursor-pointer rounded-xl px-2 py-1.5 text-left lg:px-2.5 lg:py-2 before:absolute before:inset-0 before:content-[''] focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-text"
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
                  <span className="mt-0.5 hidden truncate text-[11px] sm:block text-fg-muted">
                    {s.title || "Chưa có tiêu đề"}
                  </span>
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
