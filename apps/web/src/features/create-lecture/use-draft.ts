"use client";

import { useCallback, useRef, useState } from "react";
import type { Lecture, SubjectPackInfo } from "@lecture/design-system";
import { ApiError, getLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { draftPayload, type DraftForm } from "./draft-form";
import { isPreparing } from "./load-draft";
import { saveLesson } from "./save-lesson";

interface SavedDraft {
  lecture: Lecture;
  /** Dữ liệu đã gửi, để biết form có gì mới chưa. */
  sent: string;
}

export function isVersionConflict(err: unknown): boolean {
  return err instanceof ApiError && err.conflict?.code === "version_conflict";
}

function validPayload(form: DraftForm, packs?: readonly SubjectPackInfo[]) {
  const payload = draftPayload(form, packs);
  if (!payload) throw new Error("Số phút phải từ 5 đến 240.");
  return payload;
}

/** Bài nháp trên máy chủ. Các lần lưu chạy lần lượt để không tạo hai bài hay đụng phiên bản. */
export function useDraft(packs?: readonly SubjectPackInfo[]) {
  const { token } = useAuth();
  const packsRef = useRef(packs);
  packsRef.current = packs;
  const [saved, setSaved] = useState<SavedDraft | null>(null);
  const [missingInputs, setMissingInputs] = useState<string[]>([]);
  /** Bài nháp đã bị sửa ở nơi khác: giáo viên phải chọn giữ bản nào mới lưu tiếp. */
  const [conflict, setConflict] = useState(false);
  /** Bài trong chương trình mà lần lưu vừa rồi không gắn được. */
  const [lostItemId, setLostItemId] = useState<string | null>(null);
  const lastSaved = useRef<SavedDraft | null>(null);
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  /** Ghi nhận `form` là nội dung máy chủ đang giữ: sau khi lưu, hoặc khi mở lại bài nháp. */
  const markSaved = useCallback((lecture: Lecture, form: DraftForm) => {
    lastSaved.current = { lecture, sent: JSON.stringify(draftPayload(form, packsRef.current)) };
    setSaved(lastSaved.current);
    setMissingInputs(lecture.missing_inputs);
    setConflict(false);
    setLostItemId(null);
  }, []);

  const enqueue = useCallback((task: () => Promise<Lecture>) => {
    const next = queue.current
      .catch(() => undefined)
      .then(task)
      .catch((err) => {
        if (isVersionConflict(err)) setConflict(true);
        throw err;
      });
    queue.current = next;
    return next;
  }, []);

  const save = useCallback(
    (form: DraftForm) =>
      enqueue(async () => {
        const payload = validPayload(form, packsRef.current);
        const previous = lastSaved.current;
        if (previous?.sent === JSON.stringify(payload)) return previous.lecture;
        const result = await saveLesson(token, previous?.lecture ?? null, payload);
        markSaved(result.lecture, form);
        setLostItemId(result.lostItemId);
        return result.lecture;
      }),
    [token, markSaved, enqueue]
  );

  /** Giáo viên chọn giữ bản đang gõ: lưu đè lên bản vừa sửa ở nơi khác. */
  const overwrite = (form: DraftForm) =>
    enqueue(async () => {
      const payload = validPayload(form, packsRef.current);
      const previous = lastSaved.current;
      if (!previous) throw new Error("Bài nháp chưa được lưu lần nào.");
      const current = await getLecture(token, previous.lecture.id);
      if (!isPreparing(current)) {
        throw new Error("Bài này đã qua bước Chuẩn bị ở nơi khác nên không lưu đè được.");
      }
      // Form không có tài liệu thì gửi lại nguồn của lần lưu trước, để không lẫn nguồn nơi khác.
      const { material_id, source_page_start, source_page_end } = previous.lecture;
      const source = form.material ? {} : { material_id, source_page_start, source_page_end };
      const result = await saveLesson(token, current, { ...payload, ...source });
      markSaved(result.lecture, form);
      setLostItemId(result.lostItemId);
      return result.lecture;
    });

  /**
   * Xem lại tài liệu còn thiếu gì sau khi đọc thêm trang. Không nhận content_version mới, để
   * bản vừa sửa ở tab khác không bị ghi đè ở lần lưu sau.
   */
  const recheckMissingInputs = async (lectureId: string) => {
    const { missing_inputs } = await getLecture(token, lectureId);
    setMissingInputs(missing_inputs);
    return missing_inputs;
  };

  return {
    saved,
    missingInputs,
    conflict,
    lostItemId,
    save,
    overwrite,
    markSaved,
    recheckMissingInputs,
  };
}
