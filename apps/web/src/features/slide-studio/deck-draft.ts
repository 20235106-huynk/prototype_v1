/**
 * Bản nháp bộ slide và phát hiện xung đột theo từng ô, không phụ thuộc React để Node test được.
 */
import type { SlideDeckSpec, SlideSpec } from "@lecture/design-system";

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

const SLIDE_KEYS = [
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

type SlideKey = (typeof SLIDE_KEYS)[number];

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** Dòng trống đang gõ không được gửi lên máy chủ nên không tính khi so sánh. */
function normalizeField(key: SlideKey, value: unknown): unknown {
  if (key === "bullets" || key === "left_column" || key === "right_column") {
    return Array.isArray(value) ? value.filter((line) => String(line).trim()) : [];
  }
  return value;
}

function sameSlideContent(a: SlideSpec, b: SlideSpec): boolean {
  return SLIDE_KEYS.every((key) =>
    same(normalizeField(key, a[key]), normalizeField(key, b[key]))
  );
}

function sameDeckMeta(a: SlideDeckSpec, b: SlideDeckSpec): boolean {
  return same(a.deck_title, b.deck_title) && same(a.theme?.name, b.theme?.name);
}

export function startDraft(server: SlideDeckSpec): DeckDraft {
  return { base: server, local: server, conflicts: NONE };
}

export function isDirty(draft: DeckDraft): boolean {
  if (!sameDeckMeta(draft.local, draft.base)) return true;
  if (draft.local.slides.length !== draft.base.slides.length) return true;
  const baseById = new Map(draft.base.slides.map((s) => [s.slide_id, s]));
  return draft.local.slides.some((localSlide) => {
    const baseSlide = baseById.get(localSlide.slide_id);
    return !baseSlide || !sameSlideContent(localSlide, baseSlide);
  });
}

function mergeField<T>(
  baseVal: unknown,
  localVal: unknown,
  serverVal: unknown,
  rawLocal: T,
  rawServer: T
): { value: T; conflicted: boolean } {
  if (same(localVal, baseVal)) return { value: rawServer, conflicted: false };
  if (same(serverVal, baseVal) || same(localVal, serverVal)) {
    return { value: rawLocal, conflicted: false };
  }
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
  const localById = new Map(draft.local.slides.map((s) => [s.slide_id, s]));
  const oldConflicts = new Set(draft.conflicts.slideIds);
  const slideIds: string[] = [];

  const slides = server.slides.map((serverSlide) => {
    const { slide, conflicted } = mergeSlide(
      baseById.get(serverSlide.slide_id),
      localById.get(serverSlide.slide_id),
      serverSlide,
      oldConflicts.has(serverSlide.slide_id)
    );
    if (conflicted) slideIds.push(slide.slide_id);
    return slide;
  });

  return {
    base: server,
    local: {
      ...server,
      ...mergedDeckMeta,
      slides,
    },
    conflicts: { slideIds, deck: deckConflict },
  };
}

/**
 * Cập nhật mốc sau khi lưu thành công: ô nào vẫn bằng `sent` mà máy chủ chỉnh lại thì lấy theo
 * máy chủ; phần còn lại giữ bản đang sửa (kể cả dòng trống và chữ gõ thêm lúc chờ).
 */
export function afterSave(
  draft: DeckDraft,
  sent: SlideDeckSpec,
  server: SlideDeckSpec
): DeckDraft {
  const localById = new Map(draft.local.slides.map((s) => [s.slide_id, s]));
  const sentById = new Map(sent.slides.map((s) => [s.slide_id, s]));

  const slides = server.slides.map((serverSlide) => {
    const localSlide = localById.get(serverSlide.slide_id);
    if (!localSlide) return serverSlide;
    const sentSlide = sentById.get(serverSlide.slide_id);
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
      slides,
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
