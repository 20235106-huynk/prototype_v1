/** Quy tắc định tuyến và mở khóa cho bốn màn hình của một bài giảng. */
import type { Lecture } from "@lecture/design-system";

export type Screen = "materials" | "slides" | "narration" | "video";

export interface ScreenTab {
  id: Screen;
  label: string;
}

export interface ScreenAccess {
  allowed: boolean;
  reason: string | null;
}

export type SlideView = "outline" | "slides";

export const WIDE_CONTAINER_CLASS = "max-w-[1440px]";
export const DEFAULT_CONTAINER_CLASS = "max-w-6xl";

export const SCREENS: readonly ScreenTab[] = [
  { id: "materials", label: "1. Tài liệu" },
  { id: "slides", label: "2. Slide" },
  { id: "narration", label: "3. Lời đọc" },
  { id: "video", label: "4. Video" },
];

const SCREEN_PATH_RE = /^\/lectures\/[^/]+\/(materials|slides|narration|video)$/;

export function screenPath(lectureId: string, screen: Screen): string {
  return `/lectures/${encodeURIComponent(lectureId)}/${screen}`;
}

export function screenFromPathname(pathname: string): Screen | null {
  const clean = pathname.split(/[?#]/, 1)[0].replace(/\/+$/, "");
  const match = SCREEN_PATH_RE.exec(clean);
  return match ? (match[1] as Screen) : null;
}

/** Trang của một bài đã có. Ở đó LectureWorkspace tự vẽ thanh trên cùng và lề trang. */
export function isLecturePath(pathname: string | null | undefined): boolean {
  return /^\/lectures\/(?!new(?:\/|$))[^/]+/.test(pathname ?? "");
}

/** Chọn lớp độ rộng khung trang: mở rộng 1440px cho màn soạn slide, lời đọc và video. */
export function containerWidthClass(pathname: string | null | undefined): string {
  if (!pathname) return DEFAULT_CONTAINER_CLASS;
  const screen = screenFromPathname(pathname);
  return screen === "slides" || screen === "narration" || screen === "video"
    ? WIDE_CONTAINER_CLASS
    : DEFAULT_CONTAINER_CLASS;
}

export function screenAccess(
  lecture: Pick<Lecture, "status"> | null | undefined,
  screen: Screen,
): ScreenAccess {
  if (screen === "materials") {
    return { allowed: true, reason: null };
  }
  if (screen === "slides") {
    if (lecture != null) {
      return { allowed: true, reason: null };
    }
    return { allowed: false, reason: "Cần lưu bài nháp trước" };
  }
  if (lecture?.status === "slides_ready") {
    return { allowed: true, reason: null };
  }
  return { allowed: false, reason: "Cần soạn slide trước" };
}

export function defaultScreen(
  lecture: Pick<Lecture, "status">,
  legacyStep?: string | string[] | null,
): Screen {
  const step = Array.isArray(legacyStep) ? legacyStep[0] : legacyStep;
  if (step === "outline") return "slides";
  return lecture.status === "draft" ? "materials" : "slides";
}

export function resolveScreen(
  lecture: Pick<Lecture, "status">,
  requested: Screen,
): Screen {
  if (screenAccess(lecture, requested).allowed) return requested;
  return defaultScreen(lecture);
}

export function slideScreenView(
  lecture: Pick<Lecture, "deck">,
  viewingOutline: boolean,
): SlideView {
  if (!lecture.deck) return "outline";
  return viewingOutline ? "outline" : "slides";
}
