"use client";

/** Cột danh sách cảnh bên trái màn hình Lời đọc, kèm hình thu nhỏ, thời lượng và nhãn trạng thái. */
import React from "react";
import type { SceneAudio, SlideCanvasProps, SlideSpec } from "@lecture/design-system";
import {
  SlideThumbnailPreview,
  type SlideThumbnailDeck,
} from "@/features/slide-studio/SlideThumbnailPreview";
import { Badge } from "@/ui";
import {
  formatSceneDuration,
  resolveSceneDuration,
  sceneBadges,
  type SceneBadgeKind,
} from "./scene-plan";

export interface SceneListProps {
  slides: SlideSpec[];
  deck: SlideThumbnailDeck;
  selectedSlideId: string | null;
  audioBySlideId: Readonly<Record<string, SceneAudio>>;
  staleSlideIds: readonly string[];
  unsavedNarrationIds: readonly string[];
  speechRate: number;
  showCitations: boolean;
  renderImage?: SlideCanvasProps["renderImage"];
  renderFormulaHtml?: SlideCanvasProps["renderFormulaHtml"];
  onSelect: (slideId: string) => void;
}

function badgeVariant(kind: SceneBadgeKind) {
  switch (kind) {
    case "hidden":
      return "neutral";
    case "missing_narration":
      return "danger";
    case "stale_narration":
      return "warning";
    case "no_audio":
      return "neutral";
  }
}

export function SceneList({
  slides,
  deck,
  selectedSlideId,
  audioBySlideId,
  staleSlideIds,
  unsavedNarrationIds,
  speechRate,
  showCitations,
  renderImage,
  renderFormulaHtml,
  onSelect,
}: SceneListProps): React.JSX.Element {
  const staleSet = new Set(staleSlideIds);
  const unsavedSet = new Set(unsavedNarrationIds);

  return (
    <div className="min-w-0 max-w-full">
      <div
        role="list"
        aria-label="Danh sách cảnh"
        className="flex flex-row gap-2 overflow-x-auto pb-1 lg:flex-col lg:overflow-x-visible lg:pb-0"
      >
        {slides.map((slide) => {
          const isSelected = slide.slide_id === selectedSlideId;
          const hasUnsaved = unsavedSet.has(slide.slide_id);
          const audio = audioBySlideId[slide.slide_id] ?? null;
          const hasAudio = !hasUnsaved && Boolean(audio?.audio_url);
          const duration = resolveSceneDuration(slide, audio, speechRate, hasUnsaved);
          const durationText = formatSceneDuration(duration);
          const badges = sceneBadges(slide, { staleSlideIds: staleSet, hasAudio });

          return (
            <div
              key={slide.slide_id}
              role="listitem"
              className={`relative flex w-28 shrink-0 sm:w-40 flex-col rounded-xl border transition-colors lg:w-full ${
                isSelected
                  ? "border-brand-text bg-brand-subtle"
                  : "border-border bg-surface-elevated hover:border-border-strong"
              } ${slide.hidden_from_video ? "opacity-70" : ""}`}
            >
              <div
                data-scene-thumbnail={slide.slide_id}
                aria-hidden="true"
                inert
                className="pointer-events-none select-none p-1.5 pb-0"
              >
                <SlideThumbnailPreview
                  slide={slide}
                  deck={deck}
                  totalSlides={slides.length}
                  showCitations={showCitations}
                  renderImage={renderImage}
                  renderFormulaHtml={renderFormulaHtml}
                />
              </div>
              <button
                type="button"
                aria-current={isSelected ? "true" : undefined}
                onClick={() => onSelect(slide.slide_id)}
                className="min-w-0 flex-1 cursor-pointer rounded-xl px-2 py-1.5 text-left lg:px-2.5 lg:py-2 before:absolute before:inset-0 before:content-[''] focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-text"
              >
                <span className="flex items-center justify-between gap-2">
                  <span
                    className={`truncate text-xs font-semibold ${
                      isSelected ? "text-brand-text" : "text-fg"
                    }`}
                  >
                    Cảnh {slide.slide_number}{" "}
                  </span>
                  <span className="shrink-0 text-[11px] tabular-nums text-fg-muted">
                    {durationText}{" "}
                  </span>
                </span>
                <span className="mt-0.5 hidden truncate text-[11px] sm:block text-fg-muted">
                  {slide.title || "Chưa có tiêu đề"}{" "}
                </span>
                {badges.length > 0 && (
                  <span className="mt-1 flex flex-wrap gap-1 max-sm:[&>*]:px-1.5 max-sm:[&>*]:text-[10px] lg:mt-1.5">
                    {badges.map((badge) => (
                      <Badge key={badge.kind} variant={badgeVariant(badge.kind)}>
                        {badge.label}
                      </Badge>
                    ))}
                  </span>
                )}
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
