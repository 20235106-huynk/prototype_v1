"use client";

/** Một thanh thông báo gọn phía trên slide, chữ và nút nằm cùng hàng khi đủ rộng. */
import React from "react";
import { Button } from "@/ui";
import { HIDDEN_PART_LABELS, type HiddenPart } from "./inspector";
import type { ResolvedSlideBanner } from "./slide-banner";

type BannerTone = "info" | "warning" | "danger";

const TONE_CLASSES: Record<BannerTone, string> = {
  info: "border-border bg-surface text-fg-secondary",
  warning: "border-warning/30 bg-warning-subtle text-warning",
  danger: "border-danger/30 bg-danger-subtle text-danger",
};

export interface SlideBannerProps {
  banner: ResolvedSlideBanner | null;
  saveError: string | null;
  actionError: string | null;
  hiddenParts: readonly HiddenPart[];
  canRevertLayout: boolean;
  missingOutputs: readonly string[];
  deckLocked: boolean;
  currentLocked: boolean;
  onKeepMine: () => void;
  onDiscardConflicted: () => void;
  onSave: () => void;
  onRevertLayout: () => void;
  onOpenHiddenParts: () => void;
  onOpenSources: () => void;
  onMarkReviewed: () => void;
  onOpenOutline: () => void;
  onDismiss: () => void;
}

function bannerTone(kind: ResolvedSlideBanner["kind"]): BannerTone {
  if (kind === "save_error" || kind === "action_error") return "danger";
  if (kind === "deck_locked" || kind === "slide_locked") return "info";
  return "warning";
}

export function SlideBanner({
  banner,
  saveError,
  actionError,
  hiddenParts,
  canRevertLayout,
  missingOutputs,
  deckLocked,
  currentLocked,
  onKeepMine,
  onDiscardConflicted,
  onSave,
  onRevertLayout,
  onOpenHiddenParts,
  onOpenSources,
  onMarkReviewed,
  onOpenOutline,
  onDismiss,
}: SlideBannerProps): React.JSX.Element | null {
  if (!banner) return null;

  const tone = bannerTone(banner.kind);
  let text: React.ReactNode = null;
  let actions: React.ReactNode = null;

  switch (banner.kind) {
    case "conflict":
      text = (
        <>
          <span className="font-semibold">Slide đã được đổi ở nơi khác.</span> Trong lúc bạn sửa,
          slide đã thay đổi ở nơi khác.
        </>
      );
      actions = (
        <>
          <Button type="button" size="sm" variant="strong" onClick={onKeepMine}>
            Giữ bản đang sửa
          </Button>
          <Button type="button" size="sm" variant="secondary" onClick={onDiscardConflicted}>
            Bỏ, xem bản mới
          </Button>
        </>
      );
      break;
    case "save_error":
      text = <>Chưa lưu được: {saveError}</>;
      actions = (
        <Button type="button" size="sm" variant="secondary" disabled={deckLocked} onClick={onSave}>
          Lưu lại
        </Button>
      );
      break;
    case "action_error":
      text = actionError;
      break;
    case "deck_locked":
      text = "Hệ thống đang soạn, bạn chờ xong rồi sửa tiếp.";
      break;
    case "slide_locked":
      text = "AI đang xử lý slide này.";
      break;
    case "hidden_parts": {
      const labels = hiddenParts.map((part) => HIDDEN_PART_LABELS[part]).join(", ");
      text = `Bố cục này chưa hiện: ${labels}.`;
      actions = (
        <>
          {canRevertLayout && (
            <Button type="button" size="sm" variant="secondary" onClick={onRevertLayout}>
              Quay lại bố cục cũ
            </Button>
          )}
          <Button type="button" size="sm" variant="secondary" onClick={onOpenHiddenParts}>
            Xem phần bị ẩn
          </Button>
        </>
      );
      break;
    }
    case "needs_review":
      text = "Slide này cần kiểm tra với tài liệu.";
      actions = (
        <>
          <Button type="button" size="sm" variant="secondary" onClick={onOpenSources}>
            Xem nguồn
          </Button>
          <Button
            type="button"
            size="sm"
            variant="secondary"
            disabled={currentLocked}
            onClick={onMarkReviewed}
          >
            Tôi đã kiểm tra
          </Button>
        </>
      );
      break;
    case "too_dense":
      text = (
        <>
          <span className="font-semibold">Slide nhiều chữ quá.</span> Học sinh cuối lớp khó đọc.
          Bạn nên rút gọn hoặc tách sang slide khác.
        </>
      );
      break;
    case "slides_outdated":
      text = "Dàn ý đã thay đổi nhưng chưa cập nhật vào slide.";
      actions = (
        <Button type="button" size="sm" variant="secondary" onClick={onOpenOutline}>
          Xem dàn ý
        </Button>
      );
      break;
    case "missing_outputs":
      text = (
        <>
          <span className="font-semibold">Slide còn thiếu:</span> {missingOutputs.join(", ")}
        </>
      );
      break;
  }

  return (
    <div
      role={tone === "info" ? "status" : "alert"}
      className={`flex shrink-0 flex-wrap items-center justify-between gap-x-3 gap-y-2 rounded-xl border px-3 py-2 text-xs ${TONE_CLASSES[tone]}`}
    >
      <div className="min-w-0 flex-1 leading-relaxed">{text}</div>
      {(actions || banner.dismissible) && (
        <div className="flex shrink-0 flex-wrap items-center gap-1.5">
          {actions}
          {banner.dismissible && (
            <button
              type="button"
              aria-label="Đóng thông báo"
              onClick={onDismiss}
              className="inline-flex h-7 w-7 cursor-pointer items-center justify-center rounded-lg text-current opacity-75 transition-opacity hover:bg-surface/40 hover:opacity-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-text"
            >
              <svg
                className="h-3.5 w-3.5"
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
          )}
        </div>
      )}
    </div>
  );
}
