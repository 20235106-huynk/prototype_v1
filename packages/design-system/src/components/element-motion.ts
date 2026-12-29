import type { SlideMotionState } from "./SlideCanvas";

/** Tỷ lệ thời lượng đầu slide dùng để rải các bước (80%). */
export const ELEMENT_STEP_WINDOW = 0.8;
/** Thời gian hiện dần của mỗi bước (giây). */
export const ELEMENT_STEP_FADE_SEC = 0.4;
/** Mốc tiến độ slide bắt đầu lộ đáp án mini_quiz (70%, tức 30% cuối). */
export const QUIZ_ANSWER_REVEAL_RATIO = 0.7;

/** Tính tiến độ slide và độ mờ từng bước từ khung hình hiện tại (thuần, không phụ thuộc React/Remotion). */
export function elementMotion(
  frame: number,
  durationFrames: number,
  fps: number
): Required<Pick<SlideMotionState, "progressRatio" | "getStepProgress">> {
  if (durationFrames <= 0) {
    return {
      progressRatio: 1,
      getStepProgress: () => 1,
    };
  }

  const progressRatio = Math.min(1, Math.max(0, frame / durationFrames));
  const tailFrames = Math.max(1, (1 - ELEMENT_STEP_WINDOW) * durationFrames - 1);
  const fadeFrames = Math.max(1, Math.min(ELEMENT_STEP_FADE_SEC * fps, tailFrames));

  return {
    progressRatio,
    getStepProgress: (step: number, total: number) => {
      if (step <= 0 || total <= 1) return 1;
      const start = ELEMENT_STEP_WINDOW * durationFrames * (step / total);
      return Math.min(1, Math.max(0, (frame - start) / fadeFrames));
    },
  };
}

/** Đáp án hiện ở 30% cuối video; trên web hoặc khi không truyền tiến độ thì hiện ngay. */
export function answerRevealed(motion?: SlideMotionState): boolean {
  if (motion?.progressRatio === undefined) return true;
  return motion.progressRatio >= QUIZ_ANSWER_REVEAL_RATIO;
}
