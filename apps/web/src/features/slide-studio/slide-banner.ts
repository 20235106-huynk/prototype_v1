/** Chọn một thông báo duy nhất cần hiện trên slide, theo thứ tự gấp giảm dần. */

export type SlideBannerKind =
  | "conflict"
  | "save_error"
  | "action_error"
  | "deck_locked"
  | "slide_locked"
  | "hidden_parts"
  | "needs_review"
  | "too_dense"
  | "slides_outdated"
  | "missing_outputs";

export interface SlideBannerState {
  hasConflict: boolean;
  saveError: string | null;
  actionError: string | null;
  deckLocked: boolean;
  slideLocked: boolean;
  hiddenParts: boolean;
  needsReview: boolean;
  tooDense: boolean;
  slidesOutdated: boolean;
  missingOutputs: readonly string[];
  dismissed: ReadonlySet<string>;
}

export interface ResolvedSlideBanner {
  kind: SlideBannerKind;
  dismissible: boolean;
}

const DISMISSIBLE = new Set<SlideBannerKind>([
  "action_error",
  "hidden_parts",
  "slides_outdated",
  "missing_outputs",
]);

export function resolveSlideBanner(state: SlideBannerState): ResolvedSlideBanner | null {
  const candidates: [SlideBannerKind, boolean][] = [
    ["conflict", state.hasConflict],
    ["save_error", Boolean(state.saveError)],
    ["action_error", Boolean(state.actionError)],
    ["deck_locked", state.deckLocked],
    ["slide_locked", state.slideLocked],
    ["hidden_parts", state.hiddenParts],
    ["needs_review", state.needsReview],
    ["too_dense", state.tooDense],
    ["slides_outdated", state.slidesOutdated],
    ["missing_outputs", state.missingOutputs.length > 0],
  ];

  for (const [kind, active] of candidates) {
    if (!active) continue;
    const dismissible = DISMISSIBLE.has(kind);
    if (dismissible && state.dismissed.has(kind)) continue;
    return { kind, dismissible };
  }

  return null;
}
