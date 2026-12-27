/** Chọn bước mở đầu của bài giảng dựa trên trạng thái hiện tại. */
import type { Lecture } from "@lecture/design-system";

export type Step = "prepare" | "outline" | "slides" | "send";

export function defaultStep(
  lecture: Pick<Lecture, "status" | "active_run" | "last_failed_run">,
  startAtOutline: boolean,
): Step {
  if (lecture.status === "slides_ready") return "slides";
  if (
    lecture.status === "draft" &&
    !lecture.active_run &&
    !lecture.last_failed_run &&
    !startAtOutline
  ) {
    return "prepare";
  }
  return "outline";
}
