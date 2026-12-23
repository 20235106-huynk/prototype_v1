/** Nghe tiến độ của một bài giảng qua SSE (spec/06 mục 3). */
import type {
  AgentStreamEvent,
  Lecture,
  PlanChunkEvent,
  ProgressStreamEvent,
} from "@lecture/design-system";
import { API_BASE, ApiError } from "./client";
import { getLecture } from "./lectures";

/** Chờ bao lâu (ms) trước mỗi lần tự nối lại; hết danh sách thì thôi. */
const RETRY_DELAYS = [2000, 4000, 8000, 8000];

/** ok: đang nghe; lost: hết lượt nối lại; expired: phải đăng nhập lại. */
export type ConnectionState = "ok" | "reconnecting" | "lost" | "expired";

export interface LectureEventHandlers {
  onSnapshot: (lecture: Lecture) => void;
  onPlanChunk: (event: PlanChunkEvent) => void;
  onAgentEvent: (event: AgentStreamEvent) => void;
  onProgress: (event: ProgressStreamEvent) => void;
  onConnection: (state: ConnectionState) => void;
  /** Lần chạy xong, lỗi hoặc bị dừng: cần tải lại bài. Chỉ gọi một lần. */
  onFinished: () => void;
}

/** Nghe lần chạy `runId` và trả về hàm đóng. */
export function watchLecture(
  token: string,
  id: string,
  runId: string,
  handlers: LectureEventHandlers
) {
  let source: EventSource;
  let timer: number | undefined;
  let failures = 0;
  let stopped = false;

  function close() {
    stopped = true;
    clearTimeout(timer);
    source.close();
    window.removeEventListener("online", reconnectNow);
  }

  function finish() {
    close();
    handlers.onFinished();
  }

  function open() {
    clearTimeout(timer);
    source?.close();
    source = new EventSource(
      `${API_BASE}/api/v1/lectures/${id}/stream?token=${encodeURIComponent(token)}`
    );
    const on = <T,>(name: string, handle: (data: T) => void) =>
      source.addEventListener(name, (ev) => handle(JSON.parse((ev as MessageEvent).data) as T));

    // Máy chủ gửi "snapshot" đầu mỗi lần nối, nên nối lại là có ngay trạng thái mới nhất.
    on<Lecture>("snapshot", (lecture) => {
      failures = 0;
      handlers.onConnection("ok");
      handlers.onSnapshot(lecture);
      // Lần chạy đã kết thúc trong lúc mất kết nối.
      if (lecture.active_run?.id !== runId) finish();
    });
    on("plan_chunk", handlers.onPlanChunk);
    on("agent_event", handlers.onAgentEvent);
    on("progress", handlers.onProgress);
    for (const name of ["completed", "failed", "cancelled"]) {
      on<{ job_id: string }>(name, (data) => {
        if (data.job_id === runId) finish();
      });
    }
    // Tự nối lại thay vì để EventSource làm: nó bỏ hẳn khi máy chủ trả lỗi HTTP, và
    // không cho biết mã lỗi để nhận ra token hết hạn.
    source.onerror = () => {
      source.close();
      recover(source);
    };
  }

  /** Hỏi trạng thái thật của bài rồi mới quyết định có nối lại không. */
  async function recover(failed: EventSource) {
    let expired = false;
    try {
      const lecture = await getLecture(token, id);
      if (stopped || failed !== source) return;
      if (lecture.active_run?.id !== runId) return finish();
    } catch (err) {
      expired = err instanceof ApiError && err.status === 401;
    }
    // Trong lúc hỏi, bài đã đóng hoặc đã nối lại vì có mạng trở lại.
    if (stopped || failed !== source) return;
    // TODO(PR-FE-02): Token hết hạn thì làm mới token rồi mở lại (chờ PR-FE-01).
    if (expired) return handlers.onConnection("expired");
    const delay = RETRY_DELAYS[failures++];
    if (delay === undefined) return handlers.onConnection("lost");
    handlers.onConnection("reconnecting");
    timer = window.setTimeout(open, delay);
  }

  function reconnectNow() {
    failures = 0;
    open();
  }

  window.addEventListener("online", reconnectNow);
  open();
  return close;
}
