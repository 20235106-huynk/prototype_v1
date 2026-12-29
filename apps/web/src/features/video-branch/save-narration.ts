/** Lưu lời đọc đang sửa dở, dùng chung cho màn hình Lời đọc và Video. */
import type { Lecture, SlideSpec } from "@lecture/design-system";
import { isVersionConflict } from "@/features/create-lecture/use-draft";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { toSaveDeckPayload } from "@/features/slide-studio/save-payload";
import { saveDeck } from "@/lib/api";
import { applyEdits } from "./narration-draft";
import type { NarrationDraft } from "./use-narration-draft";

export interface SaveNarrationExtra {
  /** Slide giáo viên bấm "Vẫn khớp". */
  confirmedSlideId?: string;
  /** Đổi thêm khoảng nghỉ hoặc ẩn/hiện của một cảnh trong cùng lần lưu. */
  scene?: {
    slideId: string;
    patch: Partial<Pick<SlideSpec, "pause_after_sec" | "hidden_from_video">>;
  };
}

export async function saveNarration(
  token: string,
  state: LectureState,
  lecture: Lecture,
  draft: NarrationDraft,
  { confirmedSlideId, scene }: SaveNarrationExtra = {}
): Promise<void> {
  const deck = lecture.deck;
  if (!deck) return;
  const sent = draft.edits;
  const slides = scene
    ? deck.slides.map((slide) =>
        slide.slide_id === scene.slideId ? { ...slide, ...scene.patch } : slide
      )
    : deck.slides;
  const payload = toSaveDeckPayload(
    { ...deck, slides: applyEdits(slides, sent) },
    lecture.content_version,
    confirmedSlideId
  );
  try {
    const result = await saveDeck(token, lecture.id, payload);
    state.setLecture(result);
    draft.saved(sent, result);
  } catch (err) {
    // Tải bản mới để hiện hai lựa chọn; chữ đang sửa vẫn nằm trong bản nháp.
    if (isVersionConflict(err)) {
      await state.reload();
    }
    throw err;
  }
}
