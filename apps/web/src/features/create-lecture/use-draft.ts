"use client";

import { useCallback, useRef, useState } from "react";
import type { Lecture } from "@lecture/design-system";
import { ApiError, createLecture, getLecture, updateLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { draftPayload, type DraftForm } from "./draft-form";

interface SavedDraft {
  lecture: Lecture;
  form: DraftForm;
  /** Dữ liệu đã gửi, để biết form có gì mới chưa. */
  sent: string;
}

export function isVersionConflict(err: unknown): boolean {
  return err instanceof ApiError && err.conflict?.code === "version_conflict";
}

/** Bài nháp trên máy chủ. Các lần lưu chạy lần lượt để không tạo hai bài hay đụng phiên bản. */
export function useDraft() {
  const { token } = useAuth();
  const [saved, setSaved] = useState<SavedDraft | null>(null);
  const [missingInputs, setMissingInputs] = useState<string[]>([]);
  /** Bài nháp đã bị sửa ở nơi khác: phải tải bản mới thì mới lưu tiếp được. */
  const [conflict, setConflict] = useState(false);
  const latest = useRef<SavedDraft | null>(null);
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  /** Ghi nhận `form` là nội dung máy chủ đang giữ: sau khi lưu, hoặc khi mở lại bài nháp. */
  const keep = useCallback((lecture: Lecture, form: DraftForm) => {
    latest.current = { lecture, form, sent: JSON.stringify(draftPayload(form)) };
    setSaved(latest.current);
    setMissingInputs(lecture.missing_inputs);
    setConflict(false);
  }, []);

  const save = useCallback(
    (form: DraftForm) => {
      const next = queue.current
        .catch(() => undefined)
        .then(async () => {
          const payload = draftPayload(form);
          if (!payload) throw new Error("Số phút phải từ 5 đến 240.");
          const previous = latest.current;
          if (previous?.sent === JSON.stringify(payload)) return previous.lecture;
          const lecture = previous
            ? await updateLecture(token, previous.lecture.id, {
                ...payload,
                content_version: previous.lecture.content_version,
              })
            : await createLecture(token, payload);
          keep(lecture, form);
          return lecture;
        })
        .catch((err) => {
          if (isVersionConflict(err)) setConflict(true);
          throw err;
        });
      queue.current = next;
      return next;
    },
    [token, keep]
  );

  /**
   * Xem lại tài liệu còn thiếu gì sau khi đọc thêm trang. Không nhận content_version mới, để
   * bản vừa sửa ở tab khác không bị ghi đè ở lần lưu sau.
   */
  const recheckMissingInputs = async (lectureId: string) => {
    const { missing_inputs } = await getLecture(token, lectureId);
    setMissingInputs(missing_inputs);
    return missing_inputs;
  };

  return { saved, missingInputs, conflict, save, keep, recheckMissingInputs };
}
