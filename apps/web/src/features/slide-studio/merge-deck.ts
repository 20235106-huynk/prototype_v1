/** Gộp bản slide mới từ máy chủ với chỗ giáo viên đang sửa mà chưa lưu. */
import type { SlideDeckSpec } from "@lecture/design-system";

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** Trường nào giáo viên đã sửa (khác base) thì giữ bản đang sửa, còn lại lấy bản máy chủ. */
function keepEdits<T extends object>(base: T, local: T, server: T): T {
  const merged = { ...server };
  for (const key of Object.keys(local) as (keyof T)[]) {
    if (!same(local[key], base[key])) merged[key] = local[key];
  }
  return merged;
}

/**
 * base là bản máy chủ mà giáo viên bắt đầu sửa từ đó. Slide được ghép theo slide_id, danh sách và
 * thứ tự slide theo máy chủ.
 */
// TODO(PR-FE-06): Khi web thêm, xóa, đổi chỗ được slide thì giữ cả các thay đổi đó lúc chưa lưu.
export function mergeDeck(
  base: SlideDeckSpec | null,
  local: SlideDeckSpec | null,
  server: SlideDeckSpec | null
): SlideDeckSpec | null {
  if (!base || !local || !server) return server;
  const baseById = new Map(base.slides.map((slide) => [slide.slide_id, slide]));
  const localById = new Map(local.slides.map((slide) => [slide.slide_id, slide]));
  return {
    ...keepEdits(base, local, server),
    slides: server.slides.map((slide) => {
      const before = baseById.get(slide.slide_id);
      const editing = localById.get(slide.slide_id);
      return before && editing ? keepEdits(before, editing, slide) : slide;
    }),
  };
}
