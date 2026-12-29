/** Hàm thuần xác định phần thêm được và phần bị ẩn theo bố cục slide. */
import type { SlideSpec } from "@lecture/design-system";
import { HIDDEN_ELEMENT_LAYOUTS } from "./element-form.ts";
import { layoutShowsImage } from "./image-requests.ts";

/** Thành phần chữ thêm được từ thanh công cụ; đã có trên slide thì sửa ngay tại chỗ. */
export type AddablePart =
  | "bullets"
  | "left_column"
  | "right_column"
  | "subtitle"
  | "callout"
  | "formula_latex"
  | "code_block";

export const ADDABLE_PART_LABELS: Readonly<Record<AddablePart, string>> = {
  bullets: "Ý mới",
  left_column: "Ý cột trái",
  right_column: "Ý cột phải",
  subtitle: "Dòng mô tả phụ",
  callout: "Dòng ghi nhớ",
  formula_latex: "Công thức",
  code_block: "Đoạn mã",
};

export function getAddableParts(slide: SlideSpec): AddablePart[] {
  const parts: AddablePart[] = [];
  if (slide.layout === "two_column") parts.push("left_column", "right_column");
  else if (slide.layout !== "title") parts.push("bullets");
  if (!slide.subtitle?.trim()) parts.push("subtitle");
  if (!slide.callout?.trim()) parts.push("callout");
  if (!HIDDEN_ELEMENT_LAYOUTS.has(slide.layout)) {
    if (!slide.formula_latex?.trim()) parts.push("formula_latex");
    if (slide.layout === "code_walkthrough" && !slide.code_block?.trim()) parts.push("code_block");
  }
  return parts;
}

export type HiddenTextGroup = "bullets" | "columns" | "formula" | "code";
export type HiddenPart = HiddenTextGroup | "image" | "elements";

export const HIDDEN_PART_LABELS: Readonly<Record<HiddenPart, string>> = {
  bullets: "các ý",
  columns: "chữ hai cột",
  formula: "công thức",
  code: "đoạn mã",
  image: "hình",
  elements: "khối chuyên môn",
};

function hasText(lines?: readonly string[]): boolean {
  return (lines ?? []).some((line) => line.trim().length > 0);
}

/** Chữ đã có nhưng bố cục đang chọn không vẽ ra, nên phải sửa ở cột phải. */
export function getHiddenTextGroups(slide: SlideSpec): HiddenTextGroup[] {
  const groups: HiddenTextGroup[] = [];
  // Bố cục ưu tiên hình chỉ đủ chỗ cho ba ý.
  if (
    ((slide.layout === "title" || slide.layout === "two_column") && hasText(slide.bullets)) ||
    (slide.layout === "visual_focus" && hasText(slide.bullets?.slice(3)))
  ) {
    groups.push("bullets");
  }
  if (
    slide.layout !== "two_column" &&
    (hasText(slide.left_column) || hasText(slide.right_column))
  ) {
    groups.push("columns");
  }
  if (HIDDEN_ELEMENT_LAYOUTS.has(slide.layout)) {
    if (slide.formula_latex?.trim()) groups.push("formula");
    if (slide.code_block?.trim()) groups.push("code");
  }
  return groups;
}

/** Toàn bộ nội dung đang có trên slide nhưng bố cục hiện tại không vẽ ra. */
export function getHiddenParts(slide: SlideSpec): HiddenPart[] {
  const parts: HiddenPart[] = [...getHiddenTextGroups(slide)];
  const hasImage = Boolean(slide.image_url || slide.image_key || slide.figure);
  if (hasImage && !layoutShowsImage(slide.layout)) {
    parts.push("image");
  }
  if ((slide.elements?.length ?? 0) > 0 && HIDDEN_ELEMENT_LAYOUTS.has(slide.layout)) {
    parts.push("elements");
  }
  return parts;
}
