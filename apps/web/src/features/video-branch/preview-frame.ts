/**
 * Hàm thuần tính lại frame xem trước khi trục thời gian thay đổi.
 * Chỉ dùng `import type` để chạy kiểm tra trực tiếp bằng `node --test`.
 */
import type { SceneSegment } from "@lecture/design-system/video/timeline";

export interface RemapPreviewFrameInput {
  prevSegments: readonly SceneSegment[];
  nextSegments: readonly SceneSegment[];
  currentFrame: number;
  activeSlideId: string | null;
}

/**
 * Giữ khung xem trước ở đúng cảnh đang chọn và cùng vị trí tương đối trong cảnh đó khi
 * thời lượng hoặc danh sách cảnh thay đổi; nếu cảnh đã bị ẩn thì kẹp vào trục mới.
 */
export function remapFrameForTimeline({
  prevSegments,
  nextSegments,
  currentFrame,
  activeSlideId,
}: RemapPreviewFrameInput): number {
  if (nextSegments.length === 0) return 0;
  const maxNextFrame = Math.max(0, nextSegments[nextSegments.length - 1].endFrame - 1);

  if (activeSlideId) {
    const nextSeg = nextSegments.find((segment) => segment.slideId === activeSlideId);
    if (nextSeg) {
      const prevSeg = prevSegments.find((segment) => segment.slideId === activeSlideId);
      const offset = prevSeg ? Math.max(0, Math.round(currentFrame) - prevSeg.from) : 0;
      const maxOffset = Math.max(0, nextSeg.durationInFrames - 1);
      return nextSeg.from + Math.min(offset, maxOffset);
    }
  }

  return Math.max(0, Math.min(Math.round(currentFrame), maxNextFrame));
}
