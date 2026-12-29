/**
 * Bản nháp bộ slide và phát hiện xung đột theo từng ô, không phụ thuộc React để Node test được.
 */
import type { SlideDeckSpec, SlideSpec } from "@lecture/design-system";
import { cloneAsNewSlide, isNewSlide } from "./deck-actions.ts";

export interface DeckConflicts {
  slideIds: string[];
  deck: boolean;
}

export interface DeckDraft {
  base: SlideDeckSpec;
  local: SlideDeckSpec;
  conflicts: DeckConflicts;
}

const NONE: DeckConflicts = { slideIds: [], deck: false };

export const SLIDE_KEYS = [
  "layout",
  "title",
  "subtitle",
  "bloom_level",
  "bullets",
  "left_column",
  "right_column",
  "formula_latex",
  "code_block",
  "code_language",
  "callout",
  "image_prompt",
  "image_hint",
  "elements",
  "speaker_notes",
  "narration_script",
  "teacher_reviewed",
] as const satisfies readonly (keyof SlideSpec)[];

export type SlideKey = (typeof SLIDE_KEYS)[number];

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** Dòng trống đang gõ không được gửi lên máy chủ nên không tính khi so sánh. */
function normalizeField(key: SlideKey, value: unknown): unknown {
  if (key === "bullets" || key === "left_column" || key === "right_column") {
    return Array.isArray(value) ? value.filter((line) => String(line).trim()) : [];
  }
  return value;
}

/** Khi khớp slide mới với slide máy chủ trả về, ô trống undefined/null/""/[] coi như nhau. */
function normalizeEmpty(value: unknown): unknown {
  if (value === undefined || value === null || value === "") return null;
  if (Array.isArray(value) && value.length === 0) return null;
  return value;
}

function sameSlideContent(a: SlideSpec, b: SlideSpec): boolean {
  return SLIDE_KEYS.every((key) =>
    same(normalizeField(key, a[key]), normalizeField(key, b[key]))
  );
}

function sameNewSlideContent(localSlide: SlideSpec, serverSlide: SlideSpec): boolean {
  return SLIDE_KEYS.every((key) =>
    same(
      normalizeEmpty(normalizeField(key, localSlide[key])),
      normalizeEmpty(normalizeField(key, serverSlide[key]))
    )
  );
}

function sameDeckMeta(a: SlideDeckSpec, b: SlideDeckSpec): boolean {
  return same(a.deck_title, b.deck_title) && same(a.theme?.name, b.theme?.name);
}

function sameIdList(a: SlideSpec[], b: SlideSpec[]): boolean {
  return a.length === b.length && a.every((s, idx) => s.slide_id === b[idx].slide_id);
}

function renumber(slides: SlideSpec[]): SlideSpec[] {
  return slides.map((s, idx) => ({ ...s, slide_number: idx + 1 }));
}

export function startDraft(server: SlideDeckSpec): DeckDraft {
  return { base: server, local: server, conflicts: NONE };
}

export function isDirty(draft: DeckDraft): boolean {
  if (!sameDeckMeta(draft.local, draft.base)) return true;
  if (!sameIdList(draft.local.slides, draft.base.slides)) return true;
  return draft.local.slides.some(
    (localSlide, idx) => !sameSlideContent(localSlide, draft.base.slides[idx])
  );
}

function mergeField<T>(
  baseVal: unknown,
  localVal: unknown,
  serverVal: unknown,
  rawLocal: T,
  rawServer: T
): { value: T; conflicted: boolean } {
  // Hai bên như nhau thì giữ bản đang sửa, để dòng trống chờ gõ không biến mất sau khi tự lưu.
  if (same(localVal, serverVal)) return { value: rawLocal, conflicted: false };
  if (same(localVal, baseVal)) return { value: rawServer, conflicted: false };
  if (same(serverVal, baseVal)) return { value: rawLocal, conflicted: false };
  return { value: rawLocal, conflicted: true };
}

function mergeSlide(
  baseSlide: SlideSpec | undefined,
  localSlide: SlideSpec | undefined,
  serverSlide: SlideSpec,
  wasConflicted: boolean
): { slide: SlideSpec; conflicted: boolean } {
  if (!baseSlide || !localSlide) return { slide: serverSlide, conflicted: false };

  const merged = { ...serverSlide };
  let conflicted = false;
  for (const key of SLIDE_KEYS) {
    const result = mergeField(
      normalizeField(key, baseSlide[key]),
      normalizeField(key, localSlide[key]),
      normalizeField(key, serverSlide[key]),
      localSlide[key],
      serverSlide[key]
    );
    (merged as Record<SlideKey, unknown>)[key] = result.value;
    if (result.conflicted) conflicted = true;
  }

  // Xung đột cũ còn giữ cho tới khi giáo viên chọn hoặc hai bên trùng nhau.
  if (!conflicted && wasConflicted && !sameSlideContent(merged, serverSlide)) {
    conflicted = true;
  }
  return { slide: merged, conflicted };
}

/** Chèn `slide` vào sau slide đứng trước nó trong `referenceOrder` đang có mặt ở `target`. */
function insertAfterPredecessor(
  target: SlideSpec[],
  slide: SlideSpec,
  referenceOrder: SlideSpec[],
  refIndex: number
): void {
  const indexById = new Map(target.map((s, idx) => [s.slide_id, idx]));
  for (let i = refIndex - 1; i >= 0; i -= 1) {
    const pos = indexById.get(referenceOrder[i].slide_id);
    if (pos !== undefined) {
      target.splice(pos + 1, 0, slide);
      return;
    }
  }
  target.unshift(slide);
}

export function receive(draft: DeckDraft, server: SlideDeckSpec): DeckDraft {
  const titleMerge = mergeField(
    draft.base.deck_title,
    draft.local.deck_title,
    server.deck_title,
    draft.local.deck_title,
    server.deck_title
  );
  const themeMerge = mergeField(
    draft.base.theme?.name,
    draft.local.theme?.name,
    server.theme?.name,
    draft.local.theme,
    server.theme
  );

  let deckConflict = titleMerge.conflicted || themeMerge.conflicted;
  const mergedDeckMeta = { deck_title: titleMerge.value, theme: themeMerge.value };
  if (
    !deckConflict &&
    draft.conflicts.deck &&
    (!same(mergedDeckMeta.deck_title, server.deck_title) ||
      !same(mergedDeckMeta.theme?.name, server.theme?.name))
  ) {
    deckConflict = true;
  }

  const baseById = new Map(draft.base.slides.map((s) => [s.slide_id, s]));
  const rawLocalById = new Map(draft.local.slides.map((s) => [s.slide_id, s]));
  const serverById = new Map(server.slides.map((s) => [s.slide_id, s]));
  const oldConflicts = new Set(draft.conflicts.slideIds);

  // Khớp slide mới khi mất câu trả lời lần lưu trước: nội dung y hệt slide vừa xuất hiện ở máy chủ.
  const unmatchedServer = server.slides.filter(
    (s) => !baseById.has(s.slide_id) && !rawLocalById.has(s.slide_id)
  );
  const matchedServerIds = new Set<string>();
  const matchedNewToServer = new Map<string, SlideSpec>();

  const effectiveLocalSlides = draft.local.slides.map((localSlide) => {
    if (!isNewSlide(localSlide.slide_id)) return localSlide;
    const match = unmatchedServer.find(
      (s) => !matchedServerIds.has(s.slide_id) && sameNewSlideContent(localSlide, s)
    );
    if (!match) return localSlide;
    matchedServerIds.add(match.slide_id);
    matchedNewToServer.set(localSlide.slide_id, match);
    return { ...match };
  });

  const localById = new Map(effectiveLocalSlides.map((s) => [s.slide_id, s]));
  const localChangedList = !sameIdList(effectiveLocalSlides, draft.base.slides);
  const serverChangedList = !sameIdList(server.slides, draft.base.slides);

  const slideIds: string[] = [];
  let slides: SlideSpec[];

  if (!localChangedList && serverChangedList) {
    slides = server.slides.map((serverSlide) => {
      const { slide, conflicted } = mergeSlide(
        baseById.get(serverSlide.slide_id),
        localById.get(serverSlide.slide_id),
        serverSlide,
        oldConflicts.has(serverSlide.slide_id)
      );
      if (conflicted) slideIds.push(slide.slide_id);
      return slide;
    });

    // Slide máy chủ đã xóa mà mình đang sửa thì giữ chữ trong một slide mới.
    effectiveLocalSlides.forEach((localSlide, idx) => {
      if (serverById.has(localSlide.slide_id)) return;
      const baseSlide = baseById.get(localSlide.slide_id);
      if (baseSlide && !sameSlideContent(localSlide, baseSlide)) {
        insertAfterPredecessor(
          slides,
          cloneAsNewSlide(localSlide),
          effectiveLocalSlides,
          idx
        );
      }
    });
  } else {
    slides = [];
    for (const localSlide of effectiveLocalSlides) {
      if (isNewSlide(localSlide.slide_id)) {
        slides.push(localSlide);
        continue;
      }
      const serverSlide = serverById.get(localSlide.slide_id);
      if (serverSlide) {
        const baseSlide = matchedServerIds.has(localSlide.slide_id)
          ? serverSlide
          : baseById.get(localSlide.slide_id);
        const { slide, conflicted } = mergeSlide(
          baseSlide,
          localSlide,
          serverSlide,
          oldConflicts.has(localSlide.slide_id)
        );
        if (conflicted) slideIds.push(slide.slide_id);
        slides.push(slide);
      } else {
        const baseSlide = baseById.get(localSlide.slide_id);
        if (baseSlide && !sameSlideContent(localSlide, baseSlide)) {
          slides.push(cloneAsNewSlide(localSlide));
        }
      }
    }

    // Thêm slide mới của máy chủ hoặc slide mình vừa xóa nhưng nơi kia vừa sửa.
    server.slides.forEach((serverSlide, idx) => {
      if (localById.has(serverSlide.slide_id)) return;
      const baseSlide = baseById.get(serverSlide.slide_id);
      const serverEdited = baseSlide && !sameSlideContent(serverSlide, baseSlide);
      if (!baseSlide || serverEdited) {
        insertAfterPredecessor(slides, serverSlide, server.slides, idx);
      }
    });
  }

  return {
    base: server,
    local: {
      ...server,
      ...mergedDeckMeta,
      slides: renumber(slides),
    },
    conflicts: { slideIds, deck: deckConflict },
  };
}

/** Ghép mã tạm sang mã thật mà máy chủ vừa cấp theo vị trí trong bản đã gửi. */
export function savedSlideIds(
  sent: SlideDeckSpec,
  server: SlideDeckSpec
): Map<string, string> {
  const tempToRealId = new Map<string, string>();
  if (sent.slides.length === server.slides.length) {
    sent.slides.forEach((sentSlide, idx) => {
      const serverId = server.slides[idx].slide_id;
      if (isNewSlide(sentSlide.slide_id) && serverId !== sentSlide.slide_id) {
        tempToRealId.set(sentSlide.slide_id, serverId);
      }
    });
  }
  return tempToRealId;
}

/**
 * Cập nhật mốc sau khi lưu thành công: ghép mã thật cho slide mới theo vị trí trong `sent`,
 * ô nào vẫn bằng `sent` mà máy chủ chỉnh lại thì lấy theo máy chủ; giữ thao tác làm thêm lúc chờ.
 */
export function afterSave(
  draft: DeckDraft,
  sent: SlideDeckSpec,
  server: SlideDeckSpec
): DeckDraft {
  const tempToRealId = savedSlideIds(sent, server);

  const serverById = new Map(server.slides.map((s) => [s.slide_id, s]));
  const sentById = new Map(sent.slides.map((s) => [s.slide_id, s]));

  const slides = draft.local.slides.map((localSlide) => {
    const resolvedId = tempToRealId.get(localSlide.slide_id) ?? localSlide.slide_id;
    const serverSlide = serverById.get(resolvedId);
    if (!serverSlide) return localSlide;

    const sentSlide = sentById.get(localSlide.slide_id) ?? sentById.get(resolvedId);
    const next = { ...serverSlide };
    for (const key of SLIDE_KEYS) {
      const localNorm = normalizeField(key, localSlide[key]);
      const sentNorm = sentSlide ? normalizeField(key, sentSlide[key]) : undefined;
      const serverNorm = normalizeField(key, serverSlide[key]);
      const takeServer =
        sentSlide !== undefined &&
        same(localNorm, sentNorm) &&
        !same(serverNorm, sentNorm);
      (next as Record<SlideKey, unknown>)[key] = takeServer
        ? serverSlide[key]
        : localSlide[key];
    }
    return next;
  });

  const deck_title =
    same(draft.local.deck_title, sent.deck_title) &&
    !same(server.deck_title, sent.deck_title)
      ? server.deck_title
      : draft.local.deck_title;

  const theme =
    same(draft.local.theme?.name, sent.theme?.name) &&
    !same(server.theme?.name, sent.theme?.name)
      ? server.theme
      : draft.local.theme;

  return {
    base: server,
    local: {
      ...server,
      deck_title,
      theme,
      slides: renumber(slides),
    },
    conflicts: NONE,
  };
}

export function keepMine(draft: DeckDraft): DeckDraft {
  return { ...draft, conflicts: NONE };
}

export function discardConflicted(draft: DeckDraft): DeckDraft {
  const conflictedIds = new Set(draft.conflicts.slideIds);
  const baseById = new Map(draft.base.slides.map((s) => [s.slide_id, s]));
  const slides = draft.local.slides.map((localSlide) => {
    if (!conflictedIds.has(localSlide.slide_id)) return localSlide;
    return baseById.get(localSlide.slide_id) ?? localSlide;
  });

  return {
    ...draft,
    local: {
      ...draft.local,
      deck_title: draft.conflicts.deck ? draft.base.deck_title : draft.local.deck_title,
      theme: draft.conflicts.deck ? draft.base.theme : draft.local.theme,
      slides,
    },
    conflicts: NONE,
  };
}
