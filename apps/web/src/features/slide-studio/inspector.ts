/** Hàm thuần chọn phần chỉnh sửa ở cột phải và nhóm ô nhập theo bố cục slide. */
import type { SlideSpec } from "@lecture/design-system";
import { HIDDEN_ELEMENT_LAYOUTS } from "./element-form.ts";
import { layoutShowsImage } from "./image-requests.ts";

export type InspectorSection = "content" | "image" | "elements" | "sources";

export interface InspectorSectionInfo {
  id: InspectorSection;
  label: string;
  attention: boolean;
}

export const INSPECTOR_SECTION_LABELS: Readonly<Record<InspectorSection, string>> = {
  content: "Bố cục",
  image: "Hình ảnh",
  elements: "Khối chuyên môn",
  sources: "Nguồn",
};

export function getInspectorSections(slide: SlideSpec): InspectorSectionInfo[] {
  const hasImage = Boolean(slide.image_url || slide.image_key || slide.figure);
  const elementCount = slide.elements?.length ?? 0;
  const elementsHidden = HIDDEN_ELEMENT_LAYOUTS.has(slide.layout);
  const hasSources =
    slide.grounding_status === "needs_review" ||
    (slide.source_section_ids?.length ?? 0) > 0 ||
    (slide.source_citations?.length ?? 0) > 0;

  const sections: InspectorSectionInfo[] = [
    {
      id: "content",
      label: INSPECTOR_SECTION_LABELS.content,
      attention: false,
    },
    {
      id: "image",
      label: INSPECTOR_SECTION_LABELS.image,
      attention: hasImage && !layoutShowsImage(slide.layout),
    },
  ];

  if (!elementsHidden || elementCount > 0) {
    sections.push({
      id: "elements",
      label: INSPECTOR_SECTION_LABELS.elements,
      attention: elementCount > 0 && elementsHidden,
    });
  }

  if (hasSources) {
    sections.push({
      id: "sources",
      label: INSPECTOR_SECTION_LABELS.sources,
      attention: slide.grounding_status === "needs_review" && !slide.teacher_reviewed,
    });
  }

  return sections;
}

export function resolveInspectorSection(
  slide: SlideSpec,
  current: InspectorSection | null | undefined
): InspectorSection {
  if (current && getInspectorSections(slide).some((section) => section.id === current)) {
    return current;
  }
  return "content";
}

/** Thành phần chữ thêm được từ cột phải; đã có trên slide thì sửa ngay tại chỗ. */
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

/** Chữ đã có nhưng bố cục đang chọn không vẽ ra, nên phải sửa ở cột phải. */
export function getHiddenTextGroups(slide: SlideSpec): ("bullets" | "formula" | "code")[] {
  const groups: ("bullets" | "formula" | "code")[] = [];
  const bullets = slide.bullets?.length ?? 0;
  // Bố cục ưu tiên hình chỉ đủ chỗ cho ba ý.
  if ((slide.layout === "title" && bullets > 0) || (slide.layout === "visual_focus" && bullets > 3)) {
    groups.push("bullets");
  }
  if (HIDDEN_ELEMENT_LAYOUTS.has(slide.layout)) {
    if (slide.formula_latex?.trim()) groups.push("formula");
    if (slide.code_block?.trim()) groups.push("code");
  }
  return groups;
}
