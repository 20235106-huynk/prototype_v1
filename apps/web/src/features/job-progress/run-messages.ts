/** Câu chữ về thời gian dự kiến và tiền hoàn của một lần chạy (spec/11, mục 5 và 6). */
import type { CancelledRun, LectureRun } from "@lecture/design-system";

export function typicalTimeText(seconds: number | null): string {
  if (seconds === null) return "";
  const duration = seconds < 60 ? "dưới 1 phút" : `khoảng ${Math.round(seconds / 60)} phút`;
  return `Việc này thường mất ${duration}, tính từ các lần gần đây.`;
}

/**
 * Câu hỏi trước khi Dừng. Máy chủ mới là nơi quyết số tiền hoàn lúc xử lý, nên ở đây chỉ nói
 * quy tắc đúng với trạng thái đang thấy.
 */
export function cancelQuestion({ kind, status, credit_cost: cost }: LectureRun): string {
  const question = "Dừng việc đang làm?";
  if (!cost) return question;
  if (status === "queued") {
    return `${question} Việc còn đang chờ, dừng lúc này được hoàn ${cost} credit. Nếu vừa bắt đầu xử lý thì không hoàn.`;
  }
  // Riêng video còn chờ tới lượt ở dịch vụ dựng và chưa đọc giọng mới thì vẫn hoàn.
  if (kind === "video" && status === "assembling_video") {
    return `${question} Nếu video còn chờ tới lượt dựng và chưa đọc giọng mới, bạn được hoàn ${cost} credit; nếu không thì không hoàn.`;
  }
  return `${question} Việc đã bắt đầu nên bạn không được hoàn credit.`;
}

export function cancelResult(run: CancelledRun): string {
  if (run.status !== "cancelled") return "Việc đã kết thúc trước khi kịp dừng.";
  if (run.refunded_credits > 0) return `Đã dừng. Bạn được hoàn ${run.refunded_credits} credit.`;
  return run.credit_cost ? "Đã dừng. Lần này không được hoàn credit." : "Đã dừng.";
}
