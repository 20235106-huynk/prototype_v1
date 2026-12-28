"use client";

import { useCallback, useEffect, useState } from "react";
import type { AgentTraceEntry, Lecture, LectureEstimate } from "@lecture/design-system";
import { type ConnectionState, getEstimate, getLecture, watchLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { keepImageUrls, replaceImageUrls } from "@/lib/media-urls";
import { useAction } from "@/lib/use-action";

/** Bài giảng đang mở, chi phí dự kiến và tiến độ của lần chạy đang hoạt động. */
export function useLecture(lectureId: string) {
  const { token, refreshUser } = useAuth();
  const [lecture, setRawLecture] = useState<Lecture | null>(null);
  const [estimate, setEstimate] = useState<LectureEstimate | null>(null);
  const [message, setMessage] = useState("");
  const [planText, setPlanText] = useState("");
  const [agentEvents, setAgentEvents] = useState<AgentTraceEntry[]>([]);
  const [connection, setConnection] = useState<ConnectionState>("ok");
  // Tăng lên khi bấm "Thử lại" để mở lại luồng tiến độ.
  const [attempt, setAttempt] = useState(0);
  const { error, run } = useAction();

  // Mọi bản bài giảng mới đều giữ lại URL hình cũ nếu hình không đổi.
  const setLecture = useCallback((next: Lecture) => {
    setRawLecture((prev) => keepImageUrls(prev, next));
  }, []);

  // Không lấy được chi phí thì nút vẫn bấm được, chỉ không ghi số credit.
  const refreshEstimate = useCallback(() => {
    getEstimate(token, lectureId).then(setEstimate).catch(() => setEstimate(null));
  }, [token, lectureId]);

  const reload = useCallback(async () => {
    await run(async () => setLecture(await getLecture(token, lectureId)));
    refreshEstimate();
  }, [run, token, lectureId, setLecture, refreshEstimate]);

  // Lấy lại URL hình mới khi hình bị lỗi mà không đụng tới nội dung đang sửa.
  const refreshImages = useCallback(async () => {
    const fresh = await getLecture(token, lectureId);
    setRawLecture((prev) => replaceImageUrls(prev, fresh));
  }, [token, lectureId]);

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
      // Mỗi lần nối lại bắt đầu bằng snapshot. Chữ phát trong lúc đứt không được gửi lại, nên bỏ
      // phần đang dở để khỏi ghép hai đoạn cụt vào nhau.
      onSnapshot: (snapshot) => {
        setPlanText("");
        setLecture(snapshot);
      },
      onPlanChunk: ({ delta }) => setPlanText((prev) => prev + delta),
      onAgentEvent: (event) => setAgentEvents((prev) => [...prev, event]),
      onProgress: ({ status, progress, message: text }) => {
        // Hai trạng thái này là làm lại từ đầu: bỏ chữ của lượt trước để không bị lặp.
        if (status === "queued" || status === "analyzing") {
          setPlanText("");
          setAgentEvents([]);
        }
        setMessage(text ?? "");
        setRawLecture((prev) =>
          prev?.active_run
            ? { ...prev, active_run: { ...prev.active_run, status, progress } }
            : prev
        );
      },
      onConnection: setConnection,
      // Bài mới nhất đã tới qua onSnapshot, chỉ còn chi phí và số dư là cũ.
      onFinished: () => {
        refreshEstimate();
        refreshUser();
      },
    });
  }, [activeRunId, attempt, token, lectureId, setLecture, refreshEstimate, refreshUser]);

  const reconnect = () => setAttempt((n) => n + 1);

  return {
    lecture,
    setLecture,
    estimate,
    reload,
    refreshImages,
    refreshEstimate,
    error,
    message,
    planText,
    agentEvents,
    connection,
    reconnect,
  };
}

export type LectureState = ReturnType<typeof useLecture>;
