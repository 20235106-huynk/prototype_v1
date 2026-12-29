/**
 * Lịch sử hoàn tác và làm lại cho bộ slide (hàm thuần, không phụ thuộc React).
 */
import type { SlideDeckSpec, SlideSpec } from "@lecture/design-system";
import { cloneAsNewSlide, isNewSlide } from "./deck-actions.ts";
import { SLIDE_KEYS, type SlideKey } from "./deck-draft.ts";

export const MAX_STEPS = 40;
const MERGE_WINDOW_MS = 800;

export interface DeckHistory {
  past: SlideDeckSpec[];
  future: SlideDeckSpec[];
  /** Thông tin gộp phím gõ liên tiếp trong cùng một ô chữ. */
  lastEdit: { key: string; at: number } | null;
}

export const EMPTY_HISTORY: DeckHistory = {
  past: [],
  future: [],
  lastEdit: null,
};

export interface HistoryOptions {
  savedIds: ReadonlySet<string>;
  isLocked: (slideId: string) => boolean;
}

export type HistoryStepResult =
  | { status: "done"; history: DeckHistory; deck: SlideDeckSpec; slideId: string | null }
  | { status: "locked" }
  | { status: "empty" };

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

function sameIdList(a: SlideSpec[], b: SlideSpec[]): boolean {
  return a.length === b.length && a.every((s, idx) => s.slide_id === b[idx].slide_id);
}

function sameSlideFields(a: SlideSpec, b: SlideSpec): boolean {
  return SLIDE_KEYS.every((key) => same(a[key], b[key]));
}

function sameDeckContent(a: SlideDeckSpec, b: SlideDeckSpec): boolean {
  if (!same(a.deck_title, b.deck_title)) return false;
  if (!same(a.theme, b.theme)) return false;
  if (!sameIdList(a.slides, b.slides)) return false;
  return a.slides.every((slide, idx) => sameSlideFields(slide, b.slides[idx]));
}

/** Bỏ các dòng còn trống, vì chúng không được lưu. */
function withoutBlankLines(deck: SlideDeckSpec): SlideDeckSpec {
  const filled = (lines: string[] | undefined) => (lines ?? []).filter((line) => line.trim());
  return {
    ...deck,
    slides: deck.slides.map((slide) => ({
      ...slide,
      bullets: filled(slide.bullets),
      left_column: filled(slide.left_column),
      right_column: filled(slide.right_column),
    })),
  };
}

function renumber(slides: SlideSpec[]): SlideSpec[] {
  return slides.map((s, idx) => ({ ...s, slide_number: idx + 1 }));
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isOptionalString(value: unknown): boolean {
  return typeof value === "string" || value === null || value === undefined;
}

/**
 * Tìm đúng một ô chữ khác nhau giữa `a` và `b`.
 * Trả null nếu có từ 2 chỗ khác trở lên, đổi số mục mảng, hoặc khác giá trị không phải chữ.
 */
function findSingleTextDiff(a: unknown, b: unknown, path: string): string | null {
  if (same(a, b)) return null;

  if (isOptionalString(a) && isOptionalString(b) && (typeof a === "string" || typeof b === "string")) {
    return path;
  }

  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) return null;
    let found: string | null = null;
    for (let i = 0; i < a.length; i += 1) {
      if (same(a[i], b[i])) continue;
      if (found !== null) return null;
      const sub = findSingleTextDiff(a[i], b[i], `${path}[${i}]`);
      if (sub === null) return null;
      found = sub;
    }
    return found;
  }

  if (isPlainObject(a) && isPlainObject(b)) {
    const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
    let found: string | null = null;
    for (const k of keys) {
      if (same(a[k], b[k])) continue;
      if (found !== null) return null;
      const sub = findSingleTextDiff(a[k], b[k], `${path}.${k}`);
      if (sub === null) return null;
      found = sub;
    }
    return found;
  }

  return null;
}

/** Suy ra khóa ô chữ duy nhất vừa đổi giữa `before` và `after`, hoặc null nếu không gộp được. */
function singleTextEditKey(before: SlideDeckSpec, after: SlideDeckSpec): string | null {
  if (!same(before.theme, after.theme)) return null;
  if (!sameIdList(before.slides, after.slides)) return null;

  let found: string | null = null;
  if (!same(before.deck_title, after.deck_title)) {
    if (!isOptionalString(before.deck_title) || !isOptionalString(after.deck_title)) return null;
    found = "deck:deck_title";
  }

  for (let i = 0; i < before.slides.length; i += 1) {
    const bSlide = before.slides[i];
    const aSlide = after.slides[i];
    for (const key of SLIDE_KEYS) {
      if (same(bSlide[key], aSlide[key])) continue;
      if (found !== null) return null;
      const diff = findSingleTextDiff(bSlide[key], aSlide[key], `slide:${aSlide.slide_id}.${key}`);
      if (diff === null) return null;
      found = diff;
    }
  }

  return found;
}

function pushCapped(stack: SlideDeckSpec[], snapshot: SlideDeckSpec): SlideDeckSpec[] {
  if (stack.length >= MAX_STEPS) {
    return [...stack.slice(stack.length - MAX_STEPS + 1), snapshot];
  }
  return [...stack, snapshot];
}

/** Ghi một thay đổi vào lịch sử; gộp phím gõ liên tiếp trong cùng một ô chữ trong 800ms. */
export function recordChange(
  history: DeckHistory,
  before: SlideDeckSpec,
  after: SlideDeckSpec,
  now: number
): DeckHistory {
  if (sameDeckContent(before, after)) return history;

  const editKey = singleTextEditKey(before, after);
  if (
    editKey !== null &&
    history.lastEdit !== null &&
    history.lastEdit.key === editKey &&
    now - history.lastEdit.at >= 0 &&
    now - history.lastEdit.at <= MERGE_WINDOW_MS &&
    history.past.length > 0
  ) {
    return {
      past: history.past,
      future: [],
      lastEdit: { key: editKey, at: now },
    };
  }

  return {
    past: pushCapped(history.past, before),
    future: [],
    lastEdit: editKey !== null ? { key: editKey, at: now } : null,
  };
}

function remapDeckIds(deck: SlideDeckSpec, ids: ReadonlyMap<string, string>): SlideDeckSpec {
  let changed = false;
  const slides = deck.slides.map((slide) => {
    const mapped = ids.get(slide.slide_id);
    if (!mapped || mapped === slide.slide_id) return slide;
    changed = true;
    return { ...slide, slide_id: mapped };
  });
  return changed ? { ...deck, slides } : deck;
}

/** Đổi mã slide trong toàn bộ lịch sử (khi slide mới được cấp mã thật hoặc được tạo lại). */
export function remapSlideIds(
  history: DeckHistory,
  ids: ReadonlyMap<string, string>
): DeckHistory {
  if (ids.size === 0 || (history.past.length === 0 && history.future.length === 0)) {
    return history;
  }

  let lastEdit = history.lastEdit;
  if (lastEdit && lastEdit.key.startsWith("slide:")) {
    for (const [oldId, newId] of ids) {
      const prefix = `slide:${oldId}.`;
      if (lastEdit.key.startsWith(prefix)) {
        lastEdit = { ...lastEdit, key: `slide:${newId}.${lastEdit.key.slice(prefix.length)}` };
        break;
      }
    }
  }

  return {
    past: history.past.map((snap) => remapDeckIds(snap, ids)),
    future: history.future.map((snap) => remapDeckIds(snap, ids)),
    lastEdit,
  };
}

/** Kiểm tra bước chuyển từ `current` sang `target` có đụng tới slide đang khóa hay không. */
function touchesLockedSlide(
  current: SlideDeckSpec,
  target: SlideDeckSpec,
  isLocked: (slideId: string) => boolean
): boolean {
  const currentById = new Map(current.slides.map((s) => [s.slide_id, s]));
  const targetById = new Map(target.slides.map((s) => [s.slide_id, s]));

  for (const slide of current.slides) {
    const targetSlide = targetById.get(slide.slide_id);
    if (!targetSlide || !sameSlideFields(slide, targetSlide)) {
      if (isLocked(slide.slide_id)) return true;
    }
  }

  for (const slide of target.slides) {
    if (!currentById.has(slide.slide_id) && isLocked(slide.slide_id)) {
      return true;
    }
  }

  return false;
}

/** Tìm slide đầu tiên có thay đổi để giao diện mở đúng slide đó. */
function firstChangedSlideId(
  current: SlideDeckSpec,
  nextDeck: SlideDeckSpec
): string | null {
  const currentById = new Map(current.slides.map((s) => [s.slide_id, s]));

  for (const slide of nextDeck.slides) {
    const prev = currentById.get(slide.slide_id);
    if (!prev || !sameSlideFields(prev, slide)) {
      return slide.slide_id;
    }
  }

  for (let i = 0; i < nextDeck.slides.length; i += 1) {
    if (nextDeck.slides[i].slide_id !== current.slides[i]?.slide_id) {
      return nextDeck.slides[i].slide_id;
    }
  }

  if (nextDeck.slides.length !== current.slides.length) {
    return nextDeck.slides[nextDeck.slides.length - 1]?.slide_id ?? null;
  }

  return null;
}

function applySnapshot(
  current: SlideDeckSpec,
  target: SlideDeckSpec,
  savedIds: ReadonlySet<string>
): { deck: SlideDeckSpec; remappedIds: Map<string, string> } {
  const currentById = new Map(current.slides.map((s) => [s.slide_id, s]));
  const remappedIds = new Map<string, string>();

  const slides = target.slides.map((targetSlide) => {
    const currentSlide = currentById.get(targetSlide.slide_id);
    if (currentSlide) {
      const merged = { ...currentSlide };
      for (const key of SLIDE_KEYS) {
        (merged as Record<SlideKey, unknown>)[key] = targetSlide[key];
      }
      return merged;
    }

    if (savedIds.has(targetSlide.slide_id) || isNewSlide(targetSlide.slide_id)) {
      return { ...targetSlide };
    }

    const cloned = cloneAsNewSlide(targetSlide);
    remappedIds.set(targetSlide.slide_id, cloned.slide_id);
    return cloned;
  });

  return {
    deck: {
      ...current,
      deck_title: target.deck_title,
      theme: target.theme,
      slides: renumber(slides),
    },
    remappedIds,
  };
}

function stepHistory(
  history: DeckHistory,
  current: SlideDeckSpec,
  options: HistoryOptions,
  direction: "undo" | "redo"
): HistoryStepResult {
  const source = direction === "undo" ? history.past : history.future;
  const opposite = direction === "undo" ? history.future : history.past;

  // Bỏ qua các bản không còn khác gì current, kể cả bản chỉ thừa dòng trống đã tự biến mất.
  let idx = source.length - 1;
  while (
    idx >= 0 &&
    (sameDeckContent(current, source[idx]) ||
      sameDeckContent(current, withoutBlankLines(source[idx])))
  ) {
    idx -= 1;
  }
  if (idx < 0) return { status: "empty" };

  const target = source[idx];
  if (touchesLockedSlide(current, target, options.isLocked)) {
    return { status: "locked" };
  }

  const { deck, remappedIds } = applySnapshot(current, target, options.savedIds);
  const nextSource = source.slice(0, idx);
  const nextOpposite = pushCapped(opposite, current);

  let nextHistory: DeckHistory =
    direction === "undo"
      ? { past: nextSource, future: nextOpposite, lastEdit: null }
      : { past: nextOpposite, future: nextSource, lastEdit: null };

  if (remappedIds.size > 0) {
    nextHistory = remapSlideIds(nextHistory, remappedIds);
  }

  return {
    status: "done",
    history: nextHistory,
    deck,
    slideId: firstChangedSlideId(current, deck),
  };
}

/** Hoàn tác một bước. */
export function undo(
  history: DeckHistory,
  current: SlideDeckSpec,
  options: HistoryOptions
): HistoryStepResult {
  return stepHistory(history, current, options, "undo");
}

/** Làm lại một bước. */
export function redo(
  history: DeckHistory,
  current: SlideDeckSpec,
  options: HistoryOptions
): HistoryStepResult {
  return stepHistory(history, current, options, "redo");
}

/**
 * Cập nhật lịch sử theo thay đổi từ máy chủ hoặc AI: trường nào đổi giữa `before` và `after`
 * sẽ được ghi đè vào mọi bản trong lịch sử để hoàn tác không xóa kết quả mới.
 */
export function rebaseHistory(
  history: DeckHistory,
  before: SlideDeckSpec,
  after: SlideDeckSpec
): DeckHistory {
  if (history.past.length === 0 && history.future.length === 0) return EMPTY_HISTORY;
  if (!sameIdList(before.slides, after.slides)) return EMPTY_HISTORY;

  const titleChanged = !same(before.deck_title, after.deck_title);
  const themeChanged = !same(before.theme, after.theme);
  const changedBySlide = new Map<string, SlideKey[]>();

  for (let i = 0; i < before.slides.length; i += 1) {
    const bSlide = before.slides[i];
    const aSlide = after.slides[i];
    const keys = SLIDE_KEYS.filter((key) => !same(bSlide[key], aSlide[key]));
    if (keys.length > 0) {
      changedBySlide.set(aSlide.slide_id, keys);
    }
  }

  if (!titleChanged && !themeChanged && changedBySlide.size === 0) {
    return history;
  }

  const afterById = new Map(after.slides.map((s) => [s.slide_id, s]));
  const patchDeck = (snap: SlideDeckSpec): SlideDeckSpec => {
    let slidesChanged = false;
    const slides = snap.slides.map((slide) => {
      const keys = changedBySlide.get(slide.slide_id);
      if (!keys) return slide;
      const afterSlide = afterById.get(slide.slide_id);
      if (!afterSlide) return slide;
      slidesChanged = true;
      const patched = { ...slide };
      for (const key of keys) {
        (patched as Record<SlideKey, unknown>)[key] = afterSlide[key];
      }
      return patched;
    });

    if (!titleChanged && !themeChanged && !slidesChanged) return snap;
    return {
      ...snap,
      deck_title: titleChanged ? after.deck_title : snap.deck_title,
      theme: themeChanged ? after.theme : snap.theme,
      slides: slidesChanged ? slides : snap.slides,
    };
  };

  return {
    past: history.past.map(patchDeck),
    future: history.future.map(patchDeck),
    lastEdit: null,
  };
}
