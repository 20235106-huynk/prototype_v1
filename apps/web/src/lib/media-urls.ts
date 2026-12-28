import type { Lecture } from "@lecture/design-system";

/**
 * Khi nhận bản bài giảng mới, giữ lại image_url cũ cho các slide có image_key không đổi
 * để trình duyệt dùng tiếp cache và không nhấp nháy tải lại hình.
 */
export function keepImageUrls(prev: Lecture | null, next: Lecture): Lecture {
  if (!prev?.deck || !next.deck) return next;

  const prevUrls = new Map<string, string | null | undefined>();
  for (const slide of prev.deck.slides) {
    if (slide.image_key) {
      prevUrls.set(slide.image_key, slide.image_url);
    }
  }
  if (prevUrls.size === 0) return next;

  return {
    ...next,
    deck: {
      ...next.deck,
      slides: next.deck.slides.map((slide) => {
        if (!slide.image_key || !prevUrls.has(slide.image_key)) return slide;
        const prevUrl = prevUrls.get(slide.image_key);
        return prevUrl !== undefined ? { ...slide, image_url: prevUrl } : slide;
      }),
    },
  };
}

/**
 * Chỉ thay image_url theo image_key từ bản mới lấy về;
 * giữ nguyên chữ, thứ tự slide và content_version của bản đang mở.
 */
export function replaceImageUrls(current: Lecture | null, fresh: Lecture): Lecture | null {
  if (!current) return null;
  if (!current.deck || !fresh.deck) return current;

  const freshUrls = new Map<string, string | null | undefined>();
  for (const slide of fresh.deck.slides) {
    if (slide.image_key) {
      freshUrls.set(slide.image_key, slide.image_url);
    }
  }
  if (freshUrls.size === 0) return current;

  return {
    ...current,
    deck: {
      ...current.deck,
      slides: current.deck.slides.map((slide) => {
        if (!slide.image_key || !freshUrls.has(slide.image_key)) return slide;
        const freshUrl = freshUrls.get(slide.image_key);
        return freshUrl !== undefined ? { ...slide, image_url: freshUrl } : slide;
      }),
    },
  };
}
