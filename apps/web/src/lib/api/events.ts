/** Nghe tiến độ của một bài giảng qua SSE (spec/06 mục 3). */
import type {
  AgentStreamEvent,
  Lecture,
  PlanChunkEvent,
  ProgressStreamEvent,
} from "@lecture/design-system";
import { API_BASE } from "./client";

export interface LectureEventHandlers {
  onSnapshot: (lecture: Lecture) => void;
  onPlanChunk: (event: PlanChunkEvent) => void;
  onAgentEvent: (event: AgentStreamEvent) => void;
  onProgress: (event: ProgressStreamEvent) => void;
  /** Lần chạy xong, lỗi hoặc bị dừng: cần tải lại bài. */
  onFinished: () => void;
}

/** Mở kết nối và trả về hàm đóng. */
export function watchLecture(token: string, id: string, handlers: LectureEventHandlers) {
  const source = new EventSource(
    `${API_BASE}/api/v1/lectures/${id}/stream?token=${encodeURIComponent(token)}`
  );
  const on = <T,>(name: string, handle: (data: T) => void) =>
    source.addEventListener(name, (ev) => handle(JSON.parse((ev as MessageEvent).data) as T));

  on("snapshot", handlers.onSnapshot);
  on("plan_chunk", handlers.onPlanChunk);
  on("agent_event", handlers.onAgentEvent);
  on("progress", handlers.onProgress);
  for (const name of ["completed", "failed", "cancelled"]) {
    source.addEventListener(name, () => {
      source.close();
      handlers.onFinished();
    });
  }
  // Mất mạng thì EventSource tự nối lại, và máy chủ gửi "snapshot" mới nhất đầu tiên.
  // TODO(PR-FE-02): Token hết hạn (401) thì trình duyệt không nối lại nữa: làm mới token rồi mở lại.

  return () => source.close();
}
