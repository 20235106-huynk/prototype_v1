import type { SlideSpec } from "../types/slide";

export const DEFAULT_FPS = 30;
export const DEFAULT_PAUSE_SEC = 0.6;
export const MIN_SCENE_DURATION_SEC = 2;
export const DEFAULT_SCENE_DURATION_SEC = 6;

export interface SceneSegment {
  index: number;
  slideId: string;
  from: number;
  durationInFrames: number;
  endFrame: number;
}

/**
 * Tính thời lượng một cảnh (giây) từ thời lượng lời đọc và khoảng nghỉ sau cảnh.
 * Làm tròn 2 chữ số thập phân giống `voice_all_slides` và giữ sàn tối thiểu 2 giây.
 */
export function sceneDurationSec(
  speechDurationSec: number,
  pauseAfterSec?: number | null
): number {
  const pause = pauseAfterSec ?? DEFAULT_PAUSE_SEC;
  return Math.max(
    MIN_SCENE_DURATION_SEC,
    Math.round((speechDurationSec + pause) * 100) / 100
  );
}

/**
 * Quy đổi thời lượng ước tính của một slide sang số frame theo `fps`.
 * Nếu thời lượng không hợp lệ hoặc không dương thì dùng mặc định 6 giây.
 */
export function sceneDurationFrames(
  slide: Pick<SlideSpec, "estimated_duration_sec">,
  fps: number = DEFAULT_FPS
): number {
  const raw = slide.estimated_duration_sec;
  const sec = Number.isFinite(raw) && raw > 0 ? raw : DEFAULT_SCENE_DURATION_SEC;
  return Math.max(
    Math.round(fps * MIN_SCENE_DURATION_SEC),
    Math.round(sec * fps)
  );
}

/**
 * Dựng danh sách đoạn cảnh nối tiếp nhau trên trục thời gian theo đơn vị frame.
 */
export function buildSceneTimeline(
  slides: readonly Pick<SlideSpec, "slide_id" | "estimated_duration_sec">[],
  fps: number = DEFAULT_FPS
): SceneSegment[] {
  if (slides.length === 0) return [];

  const segments: SceneSegment[] = [];
  let offset = 0;

  for (let index = 0; index < slides.length; index += 1) {
    const slide = slides[index];
    const durationInFrames = sceneDurationFrames(slide, fps);
    const from = offset;
    const endFrame = offset + durationInFrames;
    segments.push({
      index,
      slideId: slide.slide_id,
      from,
      durationInFrames,
      endFrame,
    });
    offset = endFrame;
  }

  return segments;
}

/**
 * Tổng số frame của toàn bộ dòng thời gian (luôn khớp đúng tổng từng cảnh).
 */
export function totalTimelineFrames(segments: readonly SceneSegment[]): number {
  if (segments.length === 0) return 0;
  return segments[segments.length - 1].endFrame;
}

/**
 * Tìm cảnh tương ứng với một frame trên khoảng nửa mở `[from, endFrame)`.
 * Frame ngoài khoảng được kẹp về cảnh đầu hoặc cảnh cuối.
 */
export function findSceneAtFrame(
  segments: readonly SceneSegment[],
  frame: number
): SceneSegment | null {
  if (segments.length === 0) return null;
  if (frame < segments[0].from) return segments[0];
  if (frame >= segments[segments.length - 1].endFrame) {
    return segments[segments.length - 1];
  }

  for (const segment of segments) {
    if (frame >= segment.from && frame < segment.endFrame) {
      return segment;
    }
  }

  return segments[segments.length - 1];
}
