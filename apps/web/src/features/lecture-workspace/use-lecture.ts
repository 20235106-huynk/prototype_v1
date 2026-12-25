"use client";

import { useCallback, useEffect, useState } from "react";
import type { AgentTraceEntry, Lecture, LectureEstimate } from "@lecture/design-system";
import { type ConnectionState, getEstimate, getLecture, watchLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";

/** Bài giảng đang mở, chi phí dự kiến và tiến độ của lần chạy đang hoạt động. */
export function useLecture(lectureId: string) {
  const { token, refreshUser } = useAuth();
  const [lecture, setLecture] = useState<Lecture | null>(null);
  const [estimate, setEstimate] = useState<LectureEstimate | null>(null);
  const [message, setMessage] = useState("");
  const [planText, setPlanText] = useState("");
  const [agentEvents, setAgentEvents] = useState<AgentTraceEntry[]>([]);
  const [connection, setConnection] = useState<ConnectionState>("ok");
  // Tăng lên khi bấm "Thử lại" để mở lại luồng tiến độ.
  const [attempt, setAttempt] = useState(0);
  const { error, run } = useAction();

  const reload = useCallback(async () => {
    await run(async () => setLecture(await getLecture(token, lectureId)));
    // Không lấy được chi phí thì nút vẫn bấm được, chỉ không ghi số credit.
    getEstimate(token, lectureId).then(setEstimate).catch(() => setEstimate(null));
  }, [run, token, lectureId]);

  useEffect(() => {
    reload();
  }, [reload]);

  const activeRunId = lecture?.active_run?.id;

  useEffect(() => {
    if (!activeRunId) return;
    setMessage("");
    setPlanText("");
    setAgentEvents([]);
    setConnection("ok");
    return watchLecture(token, lectureId, activeRunId, {
      onSnapshot: setLecture,
      onPlanChunk: ({ delta }) => setPlanText((prev) => prev + delta),
      onAgentEvent: (event) => setAgentEvents((prev) => [...prev, event]),
      onProgress: ({ status, progress, message: text }) => {
        // Hai trạng thái này là làm lại từ đầu: bỏ chữ của lượt trước để không bị lặp.
        if (status === "queued" || status === "analyzing") {
          setPlanText("");
          setAgentEvents([]);
        }
        setMessage(text ?? "");
        setLecture((prev) =>
          prev?.active_run
            ? { ...prev, active_run: { ...prev.active_run, status, progress } }
            : prev
        );
      },
      onConnection: setConnection,
      onFinished: () => {
        reload();
        refreshUser();
      },
    });
  }, [activeRunId, attempt, token, lectureId, reload, refreshUser]);

  const reconnect = () => setAttempt((n) => n + 1);

  return {
    lecture,
    setLecture,
    estimate,
    reload,
    error,
    message,
    planText,
    agentEvents,
    connection,
    reconnect,
  };
}

export type LectureState = ReturnType<typeof useLecture>;
