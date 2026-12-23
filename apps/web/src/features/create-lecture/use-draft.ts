"use client";

import { useCallback, useRef, useState } from "react";
import type { CreateLecturePayload, Lecture } from "@lecture/design-system";
import { createLecture, updateLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";

/** Bài nháp trên máy chủ. Các lần lưu chạy lần lượt để không tạo hai bài hay đụng phiên bản. */
export function useDraft() {
  const { token } = useAuth();
  const [draft, setDraft] = useState<Lecture | null>(null);
  const saved = useRef<{ lecture: Lecture; sent: string } | null>(null);
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  const keep = useCallback((lecture: Lecture, sent: string) => {
    saved.current = { lecture, sent };
    setDraft(lecture);
  }, []);

  const save = useCallback(
    (payload: CreateLecturePayload) => {
      const next = queue.current
        .catch(() => undefined)
        .then(async () => {
          const previous = saved.current;
          const sent = JSON.stringify(payload);
          if (previous?.sent === sent) return previous.lecture;
          const lecture = previous
            ? await updateLecture(token, previous.lecture.id, {
                ...payload,
                content_version: previous.lecture.content_version,
              })
            : await createLecture(token, payload);
          keep(lecture, sent);
          return lecture;
        });
      queue.current = next;
      return next;
    },
    [token, keep]
  );

  /** Nối lại bài nháp đã lưu từ trước (sau khi tải lại trang). */
  const resume = useCallback((lecture: Lecture) => keep(lecture, ""), [keep]);

  return { draft, save, resume };
}
