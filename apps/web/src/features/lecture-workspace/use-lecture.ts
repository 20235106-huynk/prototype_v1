"use client";

import { useCallback, useEffect, useState } from "react";
import type { AgentTraceEntry, Lecture, LectureEstimate } from "@lecture/design-system";
import { getEstimate, getLecture, watchLecture } from "@/lib/api";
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
    return watchLecture(token, lectureId, {
      onSnapshot: setLecture,
      onPlanChunk: ({ delta }) => setPlanText((prev) => prev + delta),
      onAgentEvent: (event) => setAgentEvents((prev) => [...prev, event]),
      onProgress: ({ status, progress, message: text }) => {
        setMessage(text ?? "");
        setLecture((prev) =>
          prev?.active_run
            ? { ...prev, active_run: { ...prev.active_run, status, progress } }
            : prev
        );
      },
      onFinished: () => {
        reload();
        refreshUser();
      },
    });
  }, [activeRunId, token, lectureId, reload, refreshUser]);

  return { lecture, setLecture, estimate, reload, error, message, planText, agentEvents };
}

export type LectureState = ReturnType<typeof useLecture>;
