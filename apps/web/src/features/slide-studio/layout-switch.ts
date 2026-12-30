/** Đổi bố cục mà không mất chữ: ý chính và hai cột tự chia, tự gộp. */
import type { SlideLayout, SlideSpec } from "@lecture/design-system";

export type LayoutFields = Pick<SlideSpec, "layout" | "bullets" | "left_column" | "right_column">;

/** Một lần đổi bố cục, đủ để quay lại đúng như trước. */
export interface LayoutChange {
  slideId: string;
  before: LayoutFields;
  after: LayoutFields;
}

const MAX_BULLETS = 8;

function nonEmpty(lines: readonly string[]): string[] {
  return lines.filter((line) => line.trim().length > 0);
}

function pickFields(slide: SlideSpec): LayoutFields {
  return {
    layout: slide.layout,
    bullets: [...(slide.bullets ?? [])],
    left_column: [...(slide.left_column ?? [])],
    right_column: [...(slide.right_column ?? [])],
  };
}

function stringListEqual(a: readonly string[], b: readonly string[]): boolean {
  return a.length === b.length && a.every((item, idx) => item === b[idx]);
}

function fieldsEqual(a: LayoutFields, b: LayoutFields): boolean {
  return (
    a.layout === b.layout &&
    stringListEqual(a.bullets, b.bullets) &&
    stringListEqual(a.left_column, b.left_column) &&
    stringListEqual(a.right_column, b.right_column)
  );
}

export function switchSlideLayout(slide: SlideSpec, layout: SlideLayout): LayoutChange {
  const before = pickFields(slide);
  if (slide.layout === layout) {
    return {
      slideId: slide.slide_id,
      before,
      after: {
        layout: before.layout,
        bullets: [...before.bullets],
        left_column: [...before.left_column],
        right_column: [...before.right_column],
      },
    };
  }

  const bullets = nonEmpty(before.bullets);
  const left = nonEmpty(before.left_column);
  const right = nonEmpty(before.right_column);

  if (layout === "two_column") {
    if (left.length === 0 && right.length === 0 && bullets.length > 0) {
      const mid = Math.ceil(bullets.length / 2);
      return {
        slideId: slide.slide_id,
        before,
        after: {
          layout,
          bullets: [],
          left_column: bullets.slice(0, mid),
          right_column: bullets.slice(mid),
        },
      };
    }
  } else if (bullets.length === 0 && (left.length > 0 || right.length > 0)) {
    const merged = [...left, ...right];
    if (merged.length <= MAX_BULLETS) {
      return {
        slideId: slide.slide_id,
        before,
        after: {
          layout,
          bullets: merged,
          left_column: [],
          right_column: [],
        },
      };
    }
  }

  return {
    slideId: slide.slide_id,
    before,
    after: {
      layout,
      bullets: [...before.bullets],
      left_column: [...before.left_column],
      right_column: [...before.right_column],
    },
  };
}

export function canRevertLayout(slide: SlideSpec, change: LayoutChange | null): boolean {
  if (!change) return false;
  if (slide.slide_id !== change.slideId) return false;
  if (fieldsEqual(change.before, change.after)) return false;
  return fieldsEqual(pickFields(slide), change.after);
}
