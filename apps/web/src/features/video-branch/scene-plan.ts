/**
 * Hàm thuần cho trình sửa video theo cảnh: tính thời lượng, nhãn trạng thái, ổn định URL giọng
 * đọc, dựng deck xem trước và phân tích ô nhập khoảng nghỉ.
 * Chỉ dùng `import type` để chạy kiểm tra trực tiếp bằng `node --test`.
 */
import type { SceneAudio, SlideDeckSpec, SlideSpec } from "@lecture/design-system";

export const DEFAULT_PAUSE_SEC = 0.6;
export const MAX_PAUSE_SEC = 5;
export const MIN_SCENE_DURATION_SEC = 2;
export const DEFAULT_WORDS_PER_SEC = 2.6;

export interface SceneDuration {
  seconds: number;
  estimated: boolean;
}

export type SceneBadgeKind =
  | "hidden"
  | "missing_narration"
  | "stale_narration"
  | "no_audio";

export interface SceneBadge {
  kind: SceneBadgeKind;
  label: "Đang ẩn" | "Thiếu lời đọc" | "Lời đọc đã cũ" | "Chưa có giọng";
}

export type PauseParseResult =
  | { ok: true; value: number | null }
  | { ok: false; error: string };

/** Ước tính thời lượng lời đọc (giây) theo số từ và tốc độ đọc. */
export function estimateSpeechSec(narrationScript: string, speechRate: number): number {
  const trimmed = narrationScript.trim();
  if (!trimmed) return 0;
  const words = trimmed.split(/\s+/).length;
  const rate = Number.isFinite(speechRate) && speechRate > 0 ? speechRate : 1;
  return words / (DEFAULT_WORDS_PER_SEC * rate);
}

/**
 * Tính thời lượng hiển thị cho một cảnh: dùng thời lượng thật từ file giọng khi đã có và lời đọc
 * chưa bị sửa dở; ngược lại ước tính theo số từ, bỏ qua `estimated_duration_sec` cũ.
 */
export function resolveSceneDuration(
  slide: Pick<SlideSpec, "narration_script" | "pause_after_sec">,
  audio: Pick<SceneAudio, "audio_url" | "duration_sec"> | null | undefined,
  speechRate: number,
  hasUnsavedNarration: boolean
): SceneDuration {
  const pause = slide.pause_after_sec ?? DEFAULT_PAUSE_SEC;
  const hasValidAudio =
    !hasUnsavedNarration &&
    Boolean(audio?.audio_url) &&
    typeof audio?.duration_sec === "number" &&
    Number.isFinite(audio.duration_sec) &&
    audio.duration_sec > 0;

  if (hasValidAudio) {
    const seconds = Math.max(
      MIN_SCENE_DURATION_SEC,
      Math.round((audio!.duration_sec! + pause) * 100) / 100
    );
    return { seconds, estimated: false };
  }

  const speech = estimateSpeechSec(slide.narration_script, speechRate);
  const seconds = Math.max(
    MIN_SCENE_DURATION_SEC,
    Math.round((speech + pause) * 100) / 100
  );
  return { seconds, estimated: true };
}

/** Định dạng thời lượng cảnh theo dạng `m:ss`, thêm `~` khi là giá trị ước tính. */
export function formatSceneDuration(duration: SceneDuration): string {
  const rounded = Math.round(Math.max(0, duration.seconds));
  const minutes = Math.floor(rounded / 60);
  const secs = rounded % 60;
  const text = `${minutes}:${String(secs).padStart(2, "0")}`;
  return duration.estimated ? `~${text}` : text;
}

/** Trả về danh sách nhãn trạng thái cho một cảnh trong danh sách bên trái. */
export function sceneBadges(
  slide: Pick<SlideSpec, "slide_id" | "narration_script" | "hidden_from_video">,
  options: {
    staleSlideIds: ReadonlySet<string> | readonly string[];
    hasAudio: boolean;
  }
): SceneBadge[] {
  if (slide.hidden_from_video) {
    return [{ kind: "hidden", label: "Đang ẩn" }];
  }
  if (!slide.narration_script.trim()) {
    return [{ kind: "missing_narration", label: "Thiếu lời đọc" }];
  }
  const stale =
    options.staleSlideIds instanceof Set
      ? options.staleSlideIds
      : new Set(options.staleSlideIds);
  const badges: SceneBadge[] = [];
  if (stale.has(slide.slide_id)) {
    badges.push({ kind: "stale_narration", label: "Lời đọc đã cũ" });
  }
  if (!options.hasAudio) {
    badges.push({ kind: "no_audio", label: "Chưa có giọng" });
  }
  return badges;
}

function stripQueryAndHash(url: string): string {
  return url.split(/[?#]/, 1)[0];
}

/** Giữ nguyên URL ký cũ nếu đường dẫn file không đổi để trình phát không tải lại âm thanh. */
export function stabilizeAudioUrl(
  prevUrl: string | null | undefined,
  nextUrl: string | null | undefined
): string | null {
  if (!nextUrl) return null;
  if (prevUrl && stripQueryAndHash(prevUrl) === stripQueryAndHash(nextUrl)) {
    return prevUrl;
  }
  return nextUrl;
}

/** Ghép danh sách giọng đọc mới vào map theo `slide_id`, giữ URL cũ khi file không đổi. */
export function mergeSceneAudio(
  prev: Readonly<Record<string, SceneAudio>>,
  incoming: readonly SceneAudio[]
): Record<string, SceneAudio> {
  const next: Record<string, SceneAudio> = {};
  for (const item of incoming) {
    next[item.slide_id] = {
      ...item,
      audio_url: stabilizeAudioUrl(prev[item.slide_id]?.audio_url, item.audio_url),
    };
  }
  return next;
}

/** Dựng deck truyền cho `ScenePreview`: bỏ slide ẩn, đánh số lại, gắn giọng/phụ đề và thời lượng. */
export function buildPreviewDeck(
  deck: SlideDeckSpec,
  audioBySlideId: Readonly<Record<string, SceneAudio>>,
  speechRate: number,
  unsavedNarrationIds: ReadonlySet<string> | readonly string[]
): SlideDeckSpec {
  const unsaved =
    unsavedNarrationIds instanceof Set
      ? unsavedNarrationIds
      : new Set(unsavedNarrationIds);

  const visibleSlides = deck.slides
    .filter((slide) => !slide.hidden_from_video)
    .map((slide, index) => {
      const hasUnsaved = unsaved.has(slide.slide_id);
      const audio = audioBySlideId[slide.slide_id] ?? null;
      const duration = resolveSceneDuration(slide, audio, speechRate, hasUnsaved);
      const hasAudio = !hasUnsaved && Boolean(audio?.audio_url);

      return {
        ...slide,
        slide_number: index + 1,
        audio_url: hasAudio ? audio!.audio_url : null,
        captions: hasAudio ? (audio!.captions ?? null) : null,
        estimated_duration_sec: duration.seconds,
      };
    });

  return {
    ...deck,
    slides: visibleSlides,
  };
}

/** Chọn lại cảnh hợp lệ khi danh sách slide đổi. */
export function resolveSelectedSlideId(
  slides: readonly Pick<SlideSpec, "slide_id">[],
  currentSlideId: string | null
): string | null {
  if (slides.length === 0) return null;
  if (currentSlideId && slides.some((slide) => slide.slide_id === currentSlideId)) {
    return currentSlideId;
  }
  return slides[0].slide_id;
}

/** Chỉ đồng bộ cảnh đang chọn theo khung phát khi giáo viên không đang gõ lời đọc. */
export function shouldSyncSelectionFromPlayback(narrationFocused: boolean): boolean {
  return !narrationFocused;
}

/** Chỉ nhảy khung xem trước khi slide còn hiển thị trong video. */
export function canSeekPreviewToSlide(
  slide: Pick<SlideSpec, "hidden_from_video"> | null | undefined
): boolean {
  return Boolean(slide && !slide.hidden_from_video);
}

/** Kiểm tra mọi slide trong bài đều đang bị ẩn khỏi video. */
export function allSlidesHidden(
  slides: readonly Pick<SlideSpec, "hidden_from_video">[]
): boolean {
  return slides.length > 0 && slides.every((slide) => Boolean(slide.hidden_from_video));
}

/** Phân tích giá trị ô nhập khoảng nghỉ sau khi đọc (0..5 giây hoặc để trống = mặc định). */
export function parsePauseInput(raw: string): PauseParseResult {
  const trimmed = raw.trim();
  if (!trimmed) {
    return { ok: true, value: null };
  }
  const normalized = trimmed.replace(/,/g, ".");
  const parsed = Number(normalized);
  if (!Number.isFinite(parsed) || parsed < 0 || parsed > MAX_PAUSE_SEC) {
    return { ok: false, error: "Khoảng nghỉ phải từ 0 đến 5 giây." };
  }
  return { ok: true, value: Math.round(parsed * 100) / 100 };
}

/** Hiển thị giá trị khoảng nghỉ trong ô nhập. */
export function formatPauseInput(value: number | null | undefined): string {
  return value === null || value === undefined ? "" : String(value);
}
