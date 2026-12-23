"use client";

/**
 * Dàn ý giáo viên đang sửa mà chưa lưu. Giữ ở LectureWorkspace để chuyển bước không mất chữ.
 *
 * Bản nháp nhớ content_version lúc bắt đầu sửa. Lưu bằng số đó, nên nơi khác đã đổi bài thì máy
 * chủ trả 409 thay vì bị ghi đè.
 */
import { useState } from "react";
import type { Lecture, OutlineSection } from "@lecture/design-system";

interface Draft {
  lectureId: string;
  sections: OutlineSection[];
  baseVersion: number;
}

export function useOutlineDraft(lecture: Lecture | null) {
  const [stored, setDraft] = useState<Draft | null>(null);
  const draft = stored && stored.lectureId === lecture?.id ? stored : null;
  const version = draft?.baseVersion ?? lecture?.content_version ?? 0;

  return {
    sections: draft?.sections ?? lecture?.outline ?? [],
    version,
    edited: draft !== null,
    /** Bài đã đổi ở nơi khác sau khi bắt đầu sửa: phải để giáo viên chọn giữ bản nào. */
    conflicted: draft !== null && version !== lecture?.content_version,

    change(sections: OutlineSection[]) {
      if (!lecture) return;
      setDraft({ lectureId: lecture.id, sections, baseVersion: version });
    },

    /** Bỏ bản nháp, quay về dàn ý trên máy chủ. */
    discard: () => setDraft(null),

    /** Giáo viên chọn giữ bản đang sửa: lần lưu tới sẽ thay dàn ý trên máy chủ. */
    keep() {
      if (lecture) setDraft((old) => old && { ...old, baseVersion: lecture.content_version });
    },

    /** Máy chủ đã nhận `sent`. Chữ gõ thêm trong lúc chờ thì vẫn là bản nháp. */
    saved(sent: OutlineSection[], newVersion: number) {
      setDraft((old) =>
        !old || old.sections === sent ? null : { ...old, baseVersion: newVersion }
      );
    },
  };
}

export type OutlineDraft = ReturnType<typeof useOutlineDraft>;
