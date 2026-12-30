"use client";

/** Hộp thoại chọn loại khối chuyên môn để thêm vào slide. */
import React, { useEffect, useId, useRef } from "react";
import {
  blockModule,
  installedBlockModules,
  isBuiltinElementType,
  SLIDE_ELEMENT_META,
  type BuiltinSlideElementType,
  type SlideElementGroup,
  type SlideElementType,
} from "@lecture/design-system";
import { Button, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { packBlocksFor } from "./pack-blocks";

export const GROUP_ORDER: readonly SlideElementGroup[] = [
  "stem_math_physics",
  "computer_science",
  "humanities_business",
  "languages",
  "general",
];

export const GROUP_LABELS: Record<SlideElementGroup, string> = {
  stem_math_physics: "Toán – Lý – Hóa – Kỹ thuật",
  computer_science: "CNTT & Lập trình",
  humanities_business: "Kinh tế – Xã hội – Ngữ văn – Lịch sử",
  languages: "Ngoại ngữ",
  general: "Sư phạm dùng chung",
};

const MAX_SUGGESTED = 4;

const GROUPED_TYPES = GROUP_ORDER.map((group) => ({
  group,
  label: GROUP_LABELS[group],
  items: (
    Object.entries(SLIDE_ELEMENT_META) as [
      BuiltinSlideElementType,
      (typeof SLIDE_ELEMENT_META)[BuiltinSlideElementType],
    ][]
  )
    .filter(([, meta]) => meta.group === group)
    .map(([type, meta]) => ({ type, meta })),
}));

export interface ElementPickerProps {
  open: boolean;
  /** Mã môn học của bài giảng, dùng để lọc khối của gói môn. */
  subjectPack: string;
  /** Tên loại khối môn này hay dùng, hiện thành nhóm đầu tiên. */
  suggested: readonly string[];
  onPick: (type: SlideElementType) => void;
  onClose: () => void;
}

interface PickerItem {
  type: SlideElementType;
  label: string;
  description: string;
}

function resolveSuggested(value: string): PickerItem | null {
  if (isBuiltinElementType(value)) {
    const meta = SLIDE_ELEMENT_META[value];
    return { type: value, label: meta.label, description: meta.description };
  }
  const mod = blockModule(value);
  if (mod) {
    return { type: mod.type, label: mod.label, description: mod.description };
  }
  return null;
}

export function ElementPicker(props: ElementPickerProps): React.JSX.Element | null {
  if (!props.open) return null;
  return <ElementPickerContent {...props} />;
}

function ElementPickerContent({
  subjectPack,
  suggested,
  onPick,
  onClose,
}: ElementPickerProps) {
  const titleId = useId();
  const panelRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  // Mở hộp thoại thì đưa con trỏ vào khung; đóng thì trả về nút đã mở.
  useEffect(() => {
    const previous =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    panelRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCloseRef.current();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      if (previous && previous.isConnected) previous.focus();
    };
  }, []);

  const suggestedItems: PickerItem[] = [];
  const seen = new Set<SlideElementType>();
  for (const item of suggested) {
    const resolved = resolveSuggested(item);
    if (!resolved || seen.has(resolved.type)) continue;
    seen.add(resolved.type);
    suggestedItems.push(resolved);
    if (suggestedItems.length >= MAX_SUGGESTED) break;
  }

  const installed = installedBlockModules();
  const allowedPackTypes = new Set(
    packBlocksFor(
      installed.map((mod) => mod.type),
      subjectPack,
      suggested
    )
  );
  const packModules = installed.filter(
    (mod) => allowedPackTypes.has(mod.type) && !seen.has(mod.type)
  );

  return (
    <div
      ref={panelRef}
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      tabIndex={-1}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-3 outline-none backdrop-blur-xs sm:p-4"
    >
      <Card className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden shadow-floating">
        <CardHeader className="shrink-0">
          <CardTitle id={titleId}>Thêm khối chuyên môn</CardTitle>
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>
            Đóng
          </Button>
        </CardHeader>

        <CardContent className="flex-1 space-y-5 overflow-y-auto">
          {suggestedItems.length > 0 && (
            <section className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-fg-muted">
                Hay dùng cho môn này
              </h3>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {suggestedItems.map((item) => (
                  <button
                    key={item.type}
                    type="button"
                    onClick={() => {
                      onPick(item.type);
                      onClose();
                    }}
                    className="flex cursor-pointer flex-col items-start rounded-lg border border-border bg-surface p-3 text-left transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-text/60"
                  >
                    <span className="text-sm font-medium text-fg">{item.label}</span>
                    <span className="mt-0.5 text-xs text-fg-muted">{item.description}</span>
                  </button>
                ))}
              </div>
            </section>
          )}

          {packModules.length > 0 && (
            <section className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-fg-muted">
                Của môn học
              </h3>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {packModules.map((mod) => (
                  <button
                    key={mod.type}
                    type="button"
                    onClick={() => {
                      onPick(mod.type);
                      onClose();
                    }}
                    className="flex cursor-pointer flex-col items-start rounded-lg border border-border bg-surface p-3 text-left transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-text/60"
                  >
                    <span className="text-sm font-medium text-fg">{mod.label}</span>
                    <span className="mt-0.5 text-xs text-fg-muted">{mod.description}</span>
                  </button>
                ))}
              </div>
            </section>
          )}

          {GROUPED_TYPES.map((group) => (
            <section key={group.group} className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-fg-muted">
                {group.label}
              </h3>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {group.items.map(({ type, meta }) => (
                  <button
                    key={type}
                    type="button"
                    onClick={() => {
                      onPick(type);
                      onClose();
                    }}
                    className="flex cursor-pointer flex-col items-start rounded-lg border border-border bg-surface p-3 text-left transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-text/60"
                  >
                    <span className="text-sm font-medium text-fg">{meta.label}</span>
                    <span className="mt-0.5 text-xs text-fg-muted">{meta.description}</span>
                  </button>
                ))}
              </div>
            </section>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
