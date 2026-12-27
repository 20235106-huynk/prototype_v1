/**
 * Hàm thuần quản lý lời đọc đang sửa theo từng slide.
 * Không dùng React hay import chạy thật để chạy kiểm tra trực tiếp bằng Node.
 */
import type { SlideSpec } from "@lecture/design-system";

export type NarrationEdits = Record<string, { text: string; base: string }>;
export type ScriptSlide = Pick<SlideSpec, "slide_id" | "narration_script">;

function indexScripts(server: readonly ScriptSlide[]): Map<string, string> {
  return new Map(server.map((slide) => [slide.slide_id, slide.narration_script]));
}

/** Bỏ bản sửa của slide không còn trên máy chủ hoặc đã trùng với lời đọc hiện tại. */
export function liveEdits(
  edits: NarrationEdits,
  server: readonly ScriptSlide[]
): NarrationEdits {
  const scripts = indexScripts(server);
  const next: NarrationEdits = {};
  for (const [slideId, edit] of Object.entries(edits)) {
    const serverScript = scripts.get(slideId);
    if (serverScript !== undefined && edit.text !== serverScript) {
      next[slideId] = edit;
    }
  }
  return next;
}

/** Cập nhật lời đọc đang sửa; giữ mốc cũ nếu bản sửa còn hiệu lực, ngược lại lấy mốc máy chủ. */
export function changeEdit(
  edits: NarrationEdits,
  server: readonly ScriptSlide[],
  slideId: string,
  text: string
): NarrationEdits {
  const scripts = indexScripts(server);
  const serverScript = scripts.get(slideId);
  if (serverScript === undefined) return edits;

  const live = liveEdits(edits, server);
  if (text === serverScript) {
    const { [slideId]: _, ...rest } = live;
    return rest;
  }
  const base = live[slideId]?.base ?? serverScript;
  return { ...live, [slideId]: { text, base } };
}

/** Ghép lời đọc đang sửa vào danh sách slide để hiển thị hoặc gửi lưu. */
export function applyEdits<T extends ScriptSlide>(
  slides: readonly T[],
  edits: NarrationEdits
): T[] {
  return slides.map((slide) =>
    Object.prototype.hasOwnProperty.call(edits, slide.slide_id)
      ? { ...slide, narration_script: edits[slide.slide_id].text }
      : slide
  );
}

/** Các slide đang sửa mà lời đọc trên máy chủ đã đổi so với lúc bắt đầu sửa, theo thứ tự slide. */
export function conflictedSlideIds(
  edits: NarrationEdits,
  server: readonly ScriptSlide[]
): string[] {
  const live = liveEdits(edits, server);
  return server
    .filter((slide) => {
      const edit = live[slide.slide_id];
      return edit !== undefined && edit.base !== slide.narration_script;
    })
    .map((slide) => slide.slide_id);
}

/** Bỏ các slide đang xung đột, giữ lại bản sửa của những slide khác. */
export function dropConflicted(
  edits: NarrationEdits,
  server: readonly ScriptSlide[]
): NarrationEdits {
  const live = liveEdits(edits, server);
  const conflicted = new Set(conflictedSlideIds(live, server));
  const next: NarrationEdits = {};
  for (const [slideId, edit] of Object.entries(live)) {
    if (!conflicted.has(slideId)) {
      next[slideId] = edit;
    }
  }
  return next;
}

/** Đặt lại mốc máy chủ cho toàn bộ bản sửa còn hiệu lực khi giáo viên chọn giữ bản đang sửa. */
export function keepMine(
  edits: NarrationEdits,
  server: readonly ScriptSlide[]
): NarrationEdits {
  const scripts = indexScripts(server);
  const live = liveEdits(edits, server);
  const next: NarrationEdits = {};
  for (const [slideId, edit] of Object.entries(live)) {
    const serverScript = scripts.get(slideId);
    if (serverScript !== undefined) {
      next[slideId] = { text: edit.text, base: serverScript };
    }
  }
  return next;
}

/**
 * Dọn bản nháp sau khi lưu xong: bỏ slide còn nguyên chữ đã gửi (máy chủ có thể đã chuẩn hóa
 * lại), còn chữ gõ thêm trong lúc chờ thì giữ lại với mốc là lời đọc máy chủ vừa trả về.
 */
export function afterSave(
  edits: NarrationEdits,
  sent: NarrationEdits,
  server: readonly ScriptSlide[]
): NarrationEdits {
  const scripts = indexScripts(server);
  const next: NarrationEdits = {};
  for (const [slideId, edit] of Object.entries(edits)) {
    const serverScript = scripts.get(slideId);
    if (serverScript === undefined) continue;
    if (sent[slideId] && edit.text === sent[slideId].text) continue;
    if (edit.text === serverScript) continue;
    next[slideId] = { text: edit.text, base: serverScript };
  }
  return next;
}
