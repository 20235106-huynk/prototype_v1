import type { SlideDeckSpec } from "@lecture/design-system";

/** Tạo bản sao bộ slide dành cho cửa sổ học sinh, loại bỏ ghi chú và thông tin riêng của giáo viên. */
export function toAudienceDeck(deck: SlideDeckSpec): SlideDeckSpec {
  return {
    ...deck,
    slides: deck.slides.map((slide) => {
      const {
        speaker_notes: _speakerNotes,
        narration_script: _narrationScript,
        grounding_issues: _groundingIssues,
        previous_slide: _previousSlide,
        ...rest
      } = slide;
      return {
        ...rest,
        speaker_notes: "",
        narration_script: "",
        grounding_issues: [],
      };
    }),
  };
}

/** Tính chỉ số slide tiếp theo từ phím bấm hoặc bút trình chiếu; trả null nếu không phải phím điều hướng. */
export function indexAfterKey(key: string, index: number, total: number): number | null {
  if (total <= 0) return null;
  switch (key) {
    case "ArrowRight":
    case "ArrowDown":
    case " ":
    case "PageDown":
      return Math.min(total - 1, index + 1);
    case "ArrowLeft":
    case "ArrowUp":
    case "PageUp":
      return Math.max(0, index - 1);
    case "Home":
      return 0;
    case "End":
      return total - 1;
    default:
      return null;
  }
}

/** Phím A bật hoặc tắt hiển thị đáp án câu hỏi trắc nghiệm. */
export function isAnswerKey(key: string): boolean {
  return key === "a" || key === "A";
}

/** Danh sách số thứ tự các slide cần kiểm tra nhưng giáo viên chưa xác nhận. */
export function uncheckedSlides(deck: SlideDeckSpec): number[] {
  return deck.slides
    .filter((slide) => slide.grounding_status === "needs_review" && !slide.teacher_reviewed)
    .map((slide) => slide.slide_number);
}

/** Định dạng số giây thành đồng hồ MM:SS hoặc H:MM:SS. */
export function formatClock(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  const hours = Math.floor(safe / 3600);
  const minutes = Math.floor((safe % 3600) / 60);
  const secs = safe % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  if (hours > 0) {
    return `${hours}:${pad(minutes)}:${pad(secs)}`;
  }
  return `${pad(minutes)}:${pad(secs)}`;
}
