import type { Lecture } from "@lecture/design-system";

/** AI đang ghi lại toàn bộ dàn ý hoặc cả bộ slide. */
export function writingWholeLecture(lecture: Lecture): boolean {
  const kind = lecture.active_run?.kind;
  return kind === "outline" || kind === "slides";
}

/** Khóa sửa theo từng slide: chỉ khóa slide đang viết lại hoặc tạo hình. */
export function isSlideLocked(lecture: Lecture, slideId: string): boolean {
  if (writingWholeLecture(lecture)) return true;
  const run = lecture.active_run;
  if (!run || (run.kind !== "slide_rewrite" && run.kind !== "image")) return false;
  if (!run.target_slide_ids || run.target_slide_ids.length === 0) return true;
  return run.target_slide_ids.includes(slideId);
}

/** Khóa sửa lời đọc khi AI đang viết lại toàn bài hoặc đang chạy bước lời đọc. */
export function writingNarration(lecture: Lecture): boolean {
  return writingWholeLecture(lecture) || lecture.active_run?.kind === "narration";
}
