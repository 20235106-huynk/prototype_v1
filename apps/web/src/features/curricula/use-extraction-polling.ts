"use client";

/** Hỏi lại máy chủ cho tới khi AI tách xong bảng, giãn dần; rời màn hình thì dừng. */
import { useEffect, useRef, useState } from "react";
import type { CurriculumDetail } from "@lecture/design-system";
import { ApiError, errorMessage, getCurriculum } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const FIRST_DELAY_MS = 2000;
const MAX_DELAY_MS = 15000;

/** `extractingId`: bảng đang tách, null thì không hỏi. Trả câu báo lỗi của lần hỏi gần nhất. */
export function useExtractionPolling(
  extractingId: string | null,
  onDone: (curriculum: CurriculumDetail) => void
) {
  const { token } = useAuth();
  const [problem, setProblem] = useState("");
  const done = useRef(onDone);
  done.current = onDone;

  useEffect(() => {
    setProblem("");
    if (!extractingId) return;
    let active = true;
    let delay = FIRST_DELAY_MS;
    let timer = setTimeout(ask, delay);

    async function ask() {
      try {
        const curriculum = await getCurriculum(token, extractingId!);
        if (!active) return;
        setProblem("");
        if (curriculum.status !== "extracting") return done.current(curriculum);
      } catch (err) {
        if (!active) return;
        setProblem(errorMessage(err));
        // Đã bị xóa ở nơi khác thì hỏi nữa cũng vậy.
        if (err instanceof ApiError && err.status === 404) return;
      }
      delay = Math.min(delay * 1.5, MAX_DELAY_MS);
      timer = setTimeout(ask, delay);
    }

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [token, extractingId]);

  return problem;
}
