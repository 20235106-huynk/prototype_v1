/** Hàm thuần cho gợi ý hình và chọn nhiều slide tạo hình một lượt. */
import type { SlideSpec } from "@lecture/design-system";
import { isNewSlide } from "./deck-actions.ts";

/** Chữ hiện trong ô gợi ý: chỉ dùng image_hint, không hiện lời nhắc tiếng Anh cho model. */
export function shownHint(slide: SlideSpec): string {
  return slide.image_hint ?? "";
}

/**
 * Cập nhật gợi ý hình của slide.
 * Bỏ image_prompt cũ khi chữ thay đổi để máy chủ vẽ theo gợi ý giáo viên vừa sửa.
 */
export function withHint(slide: SlideSpec, text: string): SlideSpec {
  const nextHint = text.trim() === "" ? null : text;
  if (nextHint === (slide.image_hint ?? null)) {
    return slide;
  }
  return {
    ...slide,
    image_hint: nextHint,
    image_prompt: null,
  };
}

/** Các slide đã lưu, không bị khóa, có gợi ý hoặc lời nhắc nhưng chưa có hình. */
export function emptyFrames(
  slides: SlideSpec[],
  isLocked: (slideId: string) => boolean
): SlideSpec[] {
  return slides.filter(
    (slide) =>
      !isNewSlide(slide.slide_id) &&
      !isLocked(slide.slide_id) &&
      !slide.image_key &&
      !slide.image_url &&
      !slide.figure &&
      Boolean(slide.image_hint || slide.image_prompt)
  );
}
