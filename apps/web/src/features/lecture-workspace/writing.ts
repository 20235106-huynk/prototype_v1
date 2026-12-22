import type { Lecture } from "@lecture/design-system";

/** AI đang ghi nội dung thì khóa ô sửa. Lúc làm video vẫn sửa được. */
export function writingContent(lecture: Lecture): boolean {
  return lecture.active_run !== null && lecture.active_run.kind !== "video";
}
