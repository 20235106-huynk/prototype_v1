"use client";

/**
 * Dàn ý giáo viên đang sửa mà chưa lưu. Giữ ở LectureWorkspace để chuyển bước không mất chữ.
 *
 * Bản nháp nhớ content_version và dàn ý trên máy chủ lúc bắt đầu sửa. Nơi khác đổi dàn ý thì
 * lưu bằng số cũ, máy chủ trả 409 thay vì bị ghi đè. Chỉ phần khác của bài đổi (lời đọc, hình...)
 * thì lưu bằng số hiện tại, không hỏi.
 */
import { useState } from "react";
import type { Lecture, OutlineSection } from "@lecture/design-system";

interface Draft {
  lectureId: string;
  sections: OutlineSection[];
  baseVersion: number;
  baseOutline: OutlineSection[];
}

/** So nội dung, vì mỗi lần tải lại bài là một object mới. */
function sameOutline(a: OutlineSection[], b: OutlineSection[]) {
  return JSON.stringify(a) === JSON.stringify(b);
}

export function useOutlineDraft(lecture: Lecture | null) {
  const [stored, setDraft] = useState<Draft | null>(null);
  const draft = stored && stored.lectureId === lecture?.id ? stored : null;
  const outline = lecture?.outline ?? [];
  const baseOutline = draft?.baseOutline ?? outline;
  const version =
    draft && !sameOutline(outline, draft.baseOutline)
      ? draft.baseVersion
      : lecture?.content_version ?? 0;

  return {
    sections: draft?.sections ?? outline,
    version,
    edited: draft !== null,
    /** Dàn ý đã đổi ở nơi khác sau khi bắt đầu sửa: phải để giáo viên chọn giữ bản nào. */
    conflicted: draft !== null && version !== lecture?.content_version,

    change(sections: OutlineSection[]) {
      if (!lecture) return;
      setDraft({ lectureId: lecture.id, sections, baseVersion: version, baseOutline });
    },

    /** Bỏ bản nháp, quay về dàn ý trên máy chủ. */
    discard: () => setDraft(null),

    /** Giáo viên chọn giữ bản đang sửa: lần lưu tới sẽ thay dàn ý trên máy chủ. */
    keep() {
      if (!lecture) return;
      const current = { baseVersion: lecture.content_version, baseOutline: outline };
      setDraft((old) => old && { ...old, ...current });
    },

    /** Máy chủ đã nhận `sent`. Chữ gõ thêm trong lúc chờ thì vẫn là bản nháp. */
    saved(sent: OutlineSection[], result: Lecture) {
      const current = {
        baseVersion: result.content_version,
        baseOutline: result.outline ?? [],
      };
      setDraft((old) => (!old || old.sections === sent ? null : { ...old, ...current }));
    },
  };
}

export type OutlineDraft = ReturnType<typeof useOutlineDraft>;
