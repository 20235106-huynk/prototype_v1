/** Hàm thuần chọn phần chỉnh sửa ở cột phải và nhóm ô nhập theo bố cục slide. */
import type { SlideSpec } from "@lecture/design-system";
import { HIDDEN_ELEMENT_LAYOUTS } from "./element-form.ts";
import { layoutShowsImage } from "./image-requests.ts";

export type InspectorSection = "content" | "image" | "elements" | "sources";

export type ContentFieldGroup =
  | "basics"
  | "bullets"
  | "columns"
  | "formula"
  | "code"
  | "callout"
  | "notes";

export interface InspectorSectionInfo {
  id: InspectorSection;
  label: string;
  attention: boolean;
}

export const INSPECTOR_SECTION_LABELS: Readonly<Record<InspectorSection, string>> = {
  content: "Nội dung",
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

export function getContentFieldGroups(slide: SlideSpec): ContentFieldGroup[] {
  const groups: ContentFieldGroup[] = ["basics"];

  if (slide.layout === "two_column") {
    groups.push("columns");
  } else {
    groups.push("bullets");
  }

  if (slide.layout === "formula_walkthrough" || Boolean(slide.formula_latex?.trim())) {
    groups.push("formula");
  }

  if (slide.layout === "code_walkthrough" || Boolean(slide.code_block?.trim())) {
    groups.push("code");
  }

  groups.push("callout", "notes");
  return groups;
}
