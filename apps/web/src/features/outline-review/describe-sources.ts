import type { OutlineSection, SourceSection } from "@lecture/design-system";

/** Phần có mã nguồn không còn trong tài liệu và khoảng trang đang chọn. */
export function hasMissingSources(codes: string[], sources: SourceSection[]): boolean {
  return codes.some((code) => !sources.some((source) => source.section_code === code));
}

/** Bỏ các mã nguồn đó trước khi lưu, vì máy chủ từ chối (422) và giáo viên không tự gỡ được. */
export function dropMissingSources(
  sections: OutlineSection[],
  sources: SourceSection[]
): OutlineSection[] {
  const known = new Set(sources.map((source) => source.section_code));
  return sections.map((section) => ({
    ...section,
    source_section_ids: section.source_section_ids.filter((code) => known.has(code)),
  }));
}

/** Ví dụ "Trang nguồn: 3, 5–7". Tài liệu không chia trang thì ghi tên mục. */
export function describeSources(codes: string[], sources: SourceSection[]): string {
  const used = sources.filter((source) => codes.includes(source.section_code));
  if (used.length === 0) return "Chưa gắn trang nguồn.";
  const pages = used.flatMap(({ page_start: start, page_end: end }) => {
    if (start === null) return [];
    return end === null || end === start ? [`${start}`] : [`${start}–${end}`];
  });
  if (pages.length > 0) return `Trang nguồn: ${Array.from(new Set(pages)).join(", ")}`;
  return `Mục nguồn: ${used.map((source) => source.heading || source.section_code).join("; ")}`;
}
