/**
 * Hàm thuần tính kế hoạch viết lời đọc và dựng video.
 * Không import React để chạy kiểm tra trực tiếp bằng Node.
 */
import type { SlideSpec, VideoCustomization, VideoUpdatePlan } from "@lecture/design-system";

export type PlanSlide = Pick<
  SlideSpec,
  "slide_id" | "slide_number" | "title" | "narration_script" | "narration_edited"
>;

export interface PendingNarration {
  /** Lời đọc cũ từng sửa tay, chờ giáo viên chọn cách xử lý. */
  waiting: string[];
  /** Slide nút Viết lời đọc sẽ viết (lời trống hoặc lời cũ của AI chưa sửa dở). */
  aiWillWrite: string[];
}

export function pendingNarration(
  slides: readonly PlanSlide[],
  staleIds: readonly string[],
  draftIds: readonly string[]
): PendingNarration {
  const stale = new Set(staleIds);
  const drafted = new Set(draftIds);
  const waiting: string[] = [];
  const aiWillWrite: string[] = [];

  for (const slide of slides) {
    const isBlank = !slide.narration_script.trim();
    if (isBlank) {
      aiWillWrite.push(slide.slide_id);
      continue;
    }
    if (!stale.has(slide.slide_id)) continue;

    if (slide.narration_edited) {
      waiting.push(slide.slide_id);
    } else if (!drafted.has(slide.slide_id)) {
      aiWillWrite.push(slide.slide_id);
    }
  }

  return { waiting, aiWillWrite };
}

export function revoicedSlides(
  slides: readonly Pick<SlideSpec, "slide_id" | "slide_number" | "title">[],
  plan: VideoUpdatePlan | null
): Array<{ slide_number: number; title: string }> {
  if (!plan) return [];
  const ids = new Set(plan.revoice_slide_ids);
  return slides
    .filter((slide) => ids.has(slide.slide_id))
    .map((slide) => ({ slide_number: slide.slide_number, title: slide.title }));
}

export function videoIsCurrent({
  hasVideo,
  outdated,
  hasUnsavedNarration,
  options,
  builtOptions,
}: {
  hasVideo: boolean;
  outdated: boolean;
  hasUnsavedNarration: boolean;
  options: VideoCustomization;
  builtOptions: VideoCustomization;
}): boolean {
  if (!hasVideo || outdated || hasUnsavedNarration) return false;
  const keys = Object.keys(options) as Array<keyof VideoCustomization>;
  if (keys.length !== Object.keys(builtOptions).length) return false;
  return keys.every((key) => options[key] === builtOptions[key]);
}
