import type { SourceSection } from "@lecture/design-system";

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
