/** Nghe tiến độ của một bài giảng qua SSE (spec/06 mục 3). */
import type {
  AgentStreamEvent,
  Lecture,
  PlanChunkEvent,
  ProgressStreamEvent,
} from "@lecture/design-system";
import { API_BASE, ApiError } from "./client";
import { getLecture } from "./lectures";
import { latestToken } from "./session";

/** Chờ bao lâu (ms) trước mỗi lần tự nối lại; hết danh sách thì thôi. */
const RETRY_DELAYS = [2000, 4000, 8000, 8000];
/** Kết nối giữ được chừng này (ms) mới coi là mạng đã ổn và đếm lại số lần nối. */
const STABLE_AFTER = 10_000;
/** Hỏi trạng thái bài quá chừng này (ms) thì coi như lỗi mạng. */
const CHECK_TIMEOUT = 10_000;

/**
 * ok: đang nghe; lost: hết lượt nối lại; expired: phải đăng nhập lại;
 * gone: bài không còn hoặc không có quyền xem.
 */
export type ConnectionState = "ok" | "reconnecting" | "lost" | "expired" | "gone";

export interface LectureEventHandlers {
  onSnapshot: (lecture: Lecture) => void;
  onPlanChunk: (event: PlanChunkEvent) => void;
  onAgentEvent: (event: AgentStreamEvent) => void;
  onProgress: (event: ProgressStreamEvent) => void;
  onConnection: (state: ConnectionState) => void;
  /** Lần chạy xong, lỗi hoặc bị dừng. Gọi một lần, ngay sau onSnapshot với bài mới nhất. */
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

  function finish(lecture: Lecture) {
    close();
    handlers.onSnapshot(lecture);
    handlers.onFinished();
  }

  function open() {
    clearTimeout(timer);
    source?.close();
    source = new EventSource(
      `${API_BASE}/api/v1/lectures/${id}/stream?token=${encodeURIComponent(latestToken(token))}`
    );
    const on = <T,>(name: string, handle: (data: T) => void) =>
      source.addEventListener(name, (ev) => handle(JSON.parse((ev as MessageEvent).data) as T));

    // Máy chủ gửi "snapshot" đầu mỗi lần nối, nên nối lại là có ngay trạng thái mới nhất.
    on<Lecture>("snapshot", (lecture) => {
      // Lần chạy đã kết thúc trong lúc mất kết nối.
      if (lecture.active_run?.id !== runId) return finish(lecture);
      timer = window.setTimeout(() => (failures = 0), STABLE_AFTER);
      handlers.onConnection("ok");
      handlers.onSnapshot(lecture);
    });
    on("plan_chunk", handlers.onPlanChunk);
    on("agent_event", handlers.onAgentEvent);
    on("progress", handlers.onProgress);
    for (const name of ["completed", "failed", "cancelled"]) {
      on<{ job_id: string }>(name, (data) => {
        if (data.job_id === runId) checkRun();
      });
    }
    // Tự nối lại thay vì để EventSource làm: nó bỏ hẳn khi máy chủ trả lỗi HTTP, và
    // không cho biết mã lỗi để nhận ra token hết hạn.
    source.onerror = () => {
      handlers.onConnection("reconnecting");
      checkRun();
    };
  }

  /** Đóng luồng, tải bài mới nhất: lần chạy đã xong thì kết thúc, chưa xong hoặc lỗi thì nối lại. */
  async function checkRun() {
    const checked = source;
    checked.close();
    clearTimeout(timer);
    let lecture: Lecture | undefined;
    let errorStatus = 0;
    try {
      lecture = await getLecture(token, id, AbortSignal.timeout(CHECK_TIMEOUT));
    } catch (err) {
      if (err instanceof ApiError) errorStatus = err.status;
    }
    // Trong lúc hỏi, bài đã đóng hoặc đã nối lại vì có mạng trở lại.
    if (stopped || checked !== source) return;
    if (lecture && lecture.active_run?.id !== runId) return finish(lecture);
    // getLecture đã tự làm mới token hết hạn; còn 401 là phải đăng nhập lại.
    if (errorStatus === 401) return handlers.onConnection("expired");
    if (errorStatus === 403 || errorStatus === 404) return handlers.onConnection("gone");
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
