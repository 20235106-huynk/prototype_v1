/** Đổi bố cục mà không mất chữ: ý chính và hai cột tự chia, tự gộp. */
import type { SlideLayout, SlideSpec } from "@lecture/design-system";

export type LayoutFields = Pick<SlideSpec, "layout" | "bullets" | "left_column" | "right_column">;

/** Một lần đổi bố cục, đủ để quay lại đúng như trước. */
export interface LayoutChange {
  slideId: string;
  before: LayoutFields;
  after: LayoutFields;
}

export function switchSlideLayout(_slide: SlideSpec, _layout: SlideLayout): LayoutChange {
  throw new Error("chưa làm");
}

export function canRevertLayout(_slide: SlideSpec, _change: LayoutChange | null): boolean {
  throw new Error("chưa làm");
}
