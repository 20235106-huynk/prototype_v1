"use client";

/**
 * Lời đọc giáo viên đang sửa mà chưa lưu. Giữ ở LectureWorkspace để chuyển bước không mất chữ.
 *
 * Bản nháp nhớ lời đọc trên máy chủ của từng slide lúc bắt đầu sửa. Chỉ slide nào bị đổi ở
 * nơi khác trong lúc đang sửa mới cần hỏi giáo viên chọn giữ bản nào; các slide khác vẫn giữ
 * nguyên để không ghi đè công sức của người khác.
 */
import { useMemo, useState } from "react";
import type { Lecture, SlideSpec } from "@lecture/design-system";
import {
  afterSave,
  changeEdit,
  conflictedSlideIds,
  dropConflicted,
  keepMine,
  liveEdits,
  type NarrationEdits,
} from "./narration-draft";

interface Draft {
  lectureId: string;
  edits: NarrationEdits;
}

const EMPTY_SLIDES: readonly SlideSpec[] = [];

export function useNarrationDraft(lecture: Lecture | null) {
  const [stored, setDraft] = useState<Draft>({ lectureId: "", edits: {} });
  const server = lecture?.deck?.slides ?? EMPTY_SLIDES;
  const lectureId = lecture?.id ?? "";
  const edits = useMemo(() => {
    const active = lectureId && stored.lectureId === lectureId ? stored.edits : {};
    return liveEdits(active, server);
  }, [stored, lectureId, server]);
  const conflictedIds = useMemo(() => conflictedSlideIds(edits, server), [edits, server]);

  return {
    edits,
    edited: Object.keys(edits).length > 0,
    /** Các slide đang sửa mà lời đọc trên máy chủ đã đổi ở nơi khác. */
    conflictedIds,

    change(slideId: string, text: string) {
      if (!lecture) return;
      setDraft((old) => {
        const current = old.lectureId === lecture.id ? old.edits : {};
        return { lectureId: lecture.id, edits: changeEdit(current, server, slideId, text) };
      });
    },

    /** Chỉ bỏ bản sửa của các slide đang xung đột để xem lời đọc mới trên máy chủ. */
    discardConflicted() {
      if (!lecture) return;
      setDraft((old) => {
        const current = old.lectureId === lecture.id ? old.edits : {};
        return { lectureId: lecture.id, edits: dropConflicted(current, server) };
      });
    },

    /** Giáo viên chọn giữ bản đang sửa: lần lưu tới sẽ dùng lời đọc này cho các slide đó. */
    keep() {
      if (!lecture) return;
      setDraft((old) => {
        const current = old.lectureId === lecture.id ? old.edits : {};
        return { lectureId: lecture.id, edits: keepMine(current, server) };
      });
    },

    /** Máy chủ đã nhận `sent`. Chữ gõ thêm trong lúc chờ thì vẫn giữ lại với mốc mới. */
    saved(sent: NarrationEdits, result: Lecture) {
      const replySlides = result.deck?.slides ?? [];
      setDraft((old) => {
        const current = old.lectureId === result.id ? old.edits : {};
        return { lectureId: result.id, edits: afterSave(current, sent, replySlides) };
      });
    },
  };
}

export type NarrationDraft = ReturnType<typeof useNarrationDraft>;
