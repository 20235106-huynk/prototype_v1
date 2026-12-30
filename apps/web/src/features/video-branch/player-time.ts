/** Phép tính trên thanh thời gian của trình phát, đơn vị giây. */

export interface PlayerScene {
  title: string;
  start: number;
  end: number;
}

/** Mốc bắt đầu từng phần → các đoạn nối tiếp. Không có mốc thì cả video là một đoạn. */
export function scenesFromChapters(
  chapters: readonly { title: string; start_sec: number }[],
  duration: number
): PlayerScene[] {
  if (!(duration > 0)) return [];
  const inside = chapters.filter((chapter) => chapter.start_sec < duration);
  if (inside.length === 0) return [{ title: "", start: 0, end: duration }];
  return inside.map((chapter, index) => ({
    title: chapter.title,
    // Đoạn đầu luôn kéo về 0 để thanh không có khoảng trống.
    start: index === 0 ? 0 : chapter.start_sec,
    end: inside[index + 1]?.start_sec ?? duration,
  }));
}

/** Số thứ tự cảnh tại một giây; ngoài khoảng thì lấy cảnh đầu hoặc cuối. */
export function sceneIndexAt(scenes: readonly PlayerScene[], time: number): number {
  const next = scenes.findIndex((scene) => time < scene.end);
  return next === -1 ? scenes.length - 1 : next;
}

/** Phần đã phát của một cảnh, từ 0 đến 1. */
export function playedShare(scene: PlayerScene, time: number): number {
  const length = scene.end - scene.start;
  return length > 0 ? Math.min(1, Math.max(0, (time - scene.start) / length)) : 0;
}

/** Phím tua: mũi tên 5 giây (giữ Shift thì 1 giây), Home và End. Phím khác trả null. */
export function timeForKey(
  key: string,
  shift: boolean,
  time: number,
  duration: number
): number | null {
  const step = shift ? 1 : 5;
  const targets: Record<string, number> = {
    ArrowLeft: time - step,
    ArrowRight: time + step,
    Home: 0,
    End: duration,
  };
  const target = targets[key];
  return target === undefined ? null : Math.min(duration, Math.max(0, target));
}
