/** Đổi slide đang sửa thành dữ liệu lưu: chỉ gửi nội dung, không gửi hình hay âm thanh. */
import type {
  SaveDeckPayload,
  SlideDeckSpec,
  SlideInput,
  SlideSpec,
} from "@lecture/design-system";
import { isNewSlide } from "./deck-actions.ts";
import { elementProblems } from "./element-form.ts";

const nonEmpty = (lines: string[]) => lines.filter((line) => line.trim());

export function toSlideInput(slide: SlideSpec): SlideInput {
  const elements =
    slide.elements && elementProblems(slide.elements).length > 0
      ? undefined
      : slide.elements;
  return {
    slide_id: isNewSlide(slide.slide_id) ? null : slide.slide_id,
    layout: slide.layout,
    title: slide.title,
    subtitle: slide.subtitle,
    bloom_level: slide.bloom_level,
    bullets: nonEmpty(slide.bullets),
    left_column: nonEmpty(slide.left_column),
    right_column: nonEmpty(slide.right_column),
    formula_latex: slide.formula_latex,
    code_block: slide.code_block,
    code_language: slide.code_language,
    callout: slide.callout,
    image_prompt: slide.image_prompt,
    image_hint: slide.image_hint,
    elements,
    speaker_notes: slide.speaker_notes,
    // Máy chủ coi lời chỉ có khoảng trắng là đã có lời đọc, video sẽ im lặng ở slide đó.
    narration_script: slide.narration_script.trim() ? slide.narration_script : "",
    teacher_reviewed: slide.teacher_reviewed,
    pause_after_sec: slide.pause_after_sec ?? null,
    hidden_from_video: Boolean(slide.hidden_from_video),
  };
}

export function toSaveDeckPayload(
  deck: SlideDeckSpec,
  contentVersion: number,
  /** Slide mà giáo viên xác nhận lời đọc cũ vẫn khớp. */
  confirmedSlideId?: string
): SaveDeckPayload {
  return {
    content_version: contentVersion,
    deck_title: deck.deck_title,
    theme_name: deck.theme.name,
    slides: deck.slides.map((slide) => ({
      ...toSlideInput(slide),
      narration_confirmed: slide.slide_id === confirmedSlideId,
    })),
  };
}
