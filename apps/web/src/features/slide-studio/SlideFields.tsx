"use client";

/**
 * Phần chung ở cột phải: màu bộ slide, phần đang bị bố cục ẩn, nguồn và mục nâng cao.
 * Chữ trên slide được sửa ngay tại chỗ (SlideTextEditing).
 */
import React, { useEffect, useState } from "react";
import {
  blockModule,
  BLOOM_LEVEL_META,
  isPackElement,
  SLIDE_ELEMENT_META,
  SLIDE_THEME_LIST,
  type BloomLevel,
  type SlideSpec,
  type SlideThemeName,
} from "@lecture/design-system";
import { Button, FieldLabel, Input, Select, Textarea } from "@/ui";
import { getHiddenParts, getHiddenTextGroups } from "./inspector";
import type { SlideTarget } from "./slide-target";
import { SlideSources } from "./SlideSources";

/** Mục thu gọn ở cột phải; nội dung chỉ được dựng khi mở. */
function Collapsible({
  label,
  attention = false,
  open,
  onToggle,
  children,
}: {
  label: string;
  attention?: boolean;
  open: boolean;
  onToggle: (open: boolean) => void;
  children: React.ReactNode;
}) {
  return (
    <details
      open={open}
      onToggle={(event) => onToggle(event.currentTarget.open)}
      className="group border-t border-border pt-3"
    >
      <summary className="flex cursor-pointer list-none items-center gap-1.5 rounded text-[13px] font-medium text-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-text [&::-webkit-details-marker]:hidden">
        {label}
        {attention && (
          <>
            <span className="inline-block h-2 w-2 rounded-full bg-warning" aria-hidden="true" />
            <span className="sr-only">(cần chú ý)</span>
          </>
        )}
        <svg
          className="ml-auto h-3.5 w-3.5 text-fg-muted group-open:rotate-180"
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
      </summary>
      {open && <div className="mt-3">{children}</div>}
    </details>
  );
}

export function SlideFields({
  lectureId,
  slide,
  themeName,
  themeDisabled = false,
  sourcesOpenRequest = 0,
  onChange,
  onThemeChange,
  onSelectTarget,
}: {
  lectureId: string;
  slide: SlideSpec;
  themeName: SlideThemeName;
  themeDisabled?: boolean;
  /** Tăng mỗi khi bấm "Xem nguồn" trên thông báo để mở mục Nguồn. */
  sourcesOpenRequest?: number;
  onChange: (patch: Partial<SlideSpec>) => void;
  onThemeChange: (theme: SlideThemeName) => void;
  onSelectTarget: (target: SlideTarget) => void;
}): React.JSX.Element {
  const hiddenText = getHiddenTextGroups(slide);
  const hiddenParts = getHiddenParts(slide);
  const hasSources =
    slide.grounding_status === "needs_review" ||
    (slide.source_section_ids?.length ?? 0) > 0 ||
    (slide.source_citations?.length ?? 0) > 0;
  const needsReviewUnchecked =
    slide.grounding_status === "needs_review" && !slide.teacher_reviewed;

  const [sourcesOpen, setSourcesOpen] = useState(needsReviewUnchecked);
  const [advancedOpen, setAdvancedOpen] = useState(false);

  useEffect(() => {
    setSourcesOpen(needsReviewUnchecked);
  }, [slide.slide_id]);

  useEffect(() => {
    if (needsReviewUnchecked) setSourcesOpen(true);
  }, [needsReviewUnchecked]);

  useEffect(() => {
    if (sourcesOpenRequest > 0) setSourcesOpen(true);
  }, [sourcesOpenRequest]);

  const hiddenElements = hiddenParts.includes("elements") ? (slide.elements ?? []) : [];
  const hiddenImage = hiddenParts.includes("image");

  return (
    <>
      <div>
        <FieldLabel htmlFor="slide-deck-theme">Màu của cả bộ slide</FieldLabel>
        <Select
          id="slide-deck-theme"
          disabled={themeDisabled}
          value={themeName}
          onChange={(e) => onThemeChange(e.target.value as SlideThemeName)}
        >
          {SLIDE_THEME_LIST.map((theme) => (
            <option key={theme.name} value={theme.name}>
              {theme.label}
            </option>
          ))}
        </Select>
      </div>

      {hiddenParts.length > 0 && (
        <div className="space-y-3 rounded-xl border border-border bg-canvas-subtle p-3">
          <p className="text-xs text-warning">Bố cục này chưa hiện phần dưới đây.</p>
          {hiddenText.includes("bullets") && (
            <div>
              <FieldLabel htmlFor="slide-hidden-bullets">Các ý (mỗi dòng 1 ý)</FieldLabel>
              <Textarea
                id="slide-hidden-bullets"
                rows={4}
                value={(slide.bullets ?? []).join("\n")}
                onChange={(e) => onChange({ bullets: e.target.value.split("\n") })}
              />
            </div>
          )}
          {hiddenText.includes("columns") && (
            <>
              <div>
                <FieldLabel htmlFor="slide-hidden-left-column">Cột trái (mỗi dòng 1 ý)</FieldLabel>
                <Textarea
                  id="slide-hidden-left-column"
                  rows={3}
                  value={(slide.left_column ?? []).join("\n")}
                  onChange={(e) => onChange({ left_column: e.target.value.split("\n") })}
                />
              </div>
              <div>
                <FieldLabel htmlFor="slide-hidden-right-column">Cột phải (mỗi dòng 1 ý)</FieldLabel>
                <Textarea
                  id="slide-hidden-right-column"
                  rows={3}
                  value={(slide.right_column ?? []).join("\n")}
                  onChange={(e) => onChange({ right_column: e.target.value.split("\n") })}
                />
              </div>
            </>
          )}
          {hiddenText.includes("formula") && (
            <div>
              <FieldLabel htmlFor="slide-hidden-formula">Công thức (LaTeX)</FieldLabel>
              <Input
                id="slide-hidden-formula"
                className="font-mono text-xs"
                value={slide.formula_latex || ""}
                onChange={(e) => onChange({ formula_latex: e.target.value || null })}
              />
            </div>
          )}
          {hiddenText.includes("code") && (
            <div>
              <FieldLabel htmlFor="slide-hidden-code">Đoạn mã</FieldLabel>
              <Textarea
                id="slide-hidden-code"
                rows={3}
                className="font-mono text-xs"
                value={slide.code_block || ""}
                onChange={(e) => onChange({ code_block: e.target.value || null })}
              />
            </div>
          )}
          {(hiddenImage || hiddenElements.length > 0) && (
            <div className="flex flex-wrap gap-1.5">
              {hiddenImage && (
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => onSelectTarget({ kind: "image" })}
                >
                  Hình ảnh
                </Button>
              )}
              {hiddenElements.map((element, index) => (
                <Button
                  key={`${index}-${element.type}`}
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => onSelectTarget({ kind: "element", index })}
                >
                  {isPackElement(element)
                    ? (blockModule(element.type)?.label ?? element.type)
                    : SLIDE_ELEMENT_META[element.type].label}
                </Button>
              ))}
            </div>
          )}
        </div>
      )}

      {hasSources && (
        <Collapsible
          label="Nguồn"
          attention={needsReviewUnchecked}
          open={sourcesOpen}
          onToggle={setSourcesOpen}
        >
          <SlideSources
            lectureId={lectureId}
            slide={slide}
            onMarkReviewed={() => onChange({ teacher_reviewed: true })}
          />
        </Collapsible>
      )}

      <Collapsible label="Nâng cao" open={advancedOpen} onToggle={setAdvancedOpen}>
        <FieldLabel htmlFor="slide-bloom">Mức nhận thức</FieldLabel>
        <Select
          id="slide-bloom"
          value={slide.bloom_level || "understand"}
          onChange={(e) => onChange({ bloom_level: e.target.value as BloomLevel })}
        >
          {Object.entries(BLOOM_LEVEL_META).map(([key, meta]) => (
            <option key={key} value={key}>
              {meta.label}
            </option>
          ))}
        </Select>
      </Collapsible>
    </>
  );
}
