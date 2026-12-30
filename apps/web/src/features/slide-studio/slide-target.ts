/** Lựa chọn duy nhất trên một slide: phần chung, hình ảnh, hoặc một khối chuyên môn. */
import type { SlideSpec } from "@lecture/design-system";

export type SlideTarget =
  | { kind: "slide" }
  | { kind: "image" }
  | { kind: "element"; index: number };

const ELEMENT_PATH = /^elements\.(\d+)(?:\.|$)/;

/** Đoạn chữ đang gõ thuộc về khối nào, hoặc thuộc phần chung của slide. */
export function targetOfText(path: string): SlideTarget {
  const match = ELEMENT_PATH.exec(path);
  if (match) return { kind: "element", index: Number(match[1]) };
  return { kind: "slide" };
}

/** Khối đã bị xóa hay hoàn tác mất thì quay về phần chung của slide. */
export function resolveTarget(
  slide: Pick<SlideSpec, "elements">,
  target: SlideTarget
): SlideTarget {
  if (target.kind !== "element") return target;
  const count = slide.elements?.length ?? 0;
  if (Number.isInteger(target.index) && target.index >= 0 && target.index < count) {
    return target;
  }
  return { kind: "slide" };
}
