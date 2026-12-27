"use client";

/**
 * Thông tin tiết dạy giáo viên đang sửa mà chưa lưu. Giữ ở LectureWorkspace để chuyển bước không mất chữ.
 *
 * Bản nháp nhớ content_version và thông tin trên máy chủ lúc bắt đầu sửa. Nơi khác đổi thông tin
 * tiết dạy hoặc nguồn thì lưu bằng số cũ, máy chủ trả 409 thay vì bị ghi đè. Chỉ phần khác của
 * bài đổi (dàn ý, slide...) thì lưu bằng số hiện tại, không hỏi.
 */
import { useState } from "react";
import type { Lecture } from "@lecture/design-system";
import {
  EMPTY_LESSON,
  lessonFromLecture,
  type LessonValues,
} from "@/features/create-lecture/lesson-values";
import {
  isConflicted,
  versionToSend,
  type LessonDraft,
  type LessonSnapshot,
} from "./lesson-draft";

function snapshotFromLecture(lecture: Lecture): LessonSnapshot {
  return {
    lesson: lessonFromLecture(lecture),
    materialId: lecture.material_id,
    pageStart: lecture.source_page_start,
    pageEnd: lecture.source_page_end,
  };
}

export function useLessonDraft(lecture: Lecture | null) {
  const [stored, setDraft] = useState<LessonDraft | null>(null);
  const draft = stored && stored.lectureId === lecture?.id ? stored : null;
  const server = lecture ? snapshotFromLecture(lecture) : null;
  const serverVersion = lecture?.content_version ?? 0;
  const version = server ? versionToSend(draft, server, serverVersion) : 0;

  return {
    values: draft?.values ?? server?.lesson ?? EMPTY_LESSON,
    version,
    edited: draft !== null,
    /** Thông tin tiết dạy hoặc nguồn đã đổi ở nơi khác sau khi bắt đầu sửa. */
    conflicted: server !== null && isConflicted(draft, server, serverVersion),

    change(values: LessonValues) {
      if (!lecture || !server) return;
      setDraft((old) => {
        const active = old && old.lectureId === lecture.id ? old : null;
        return {
          lectureId: lecture.id,
          values,
          base: active?.base ?? server,
          baseVersion: active ? versionToSend(active, server, serverVersion) : serverVersion,
        };
      });
    },

    /** Bắt đầu bản nháp nếu chưa có, dùng khi giáo viên chỉ mới đổi tài liệu hoặc khoảng trang. */
    touch() {
      if (!lecture || !server) return;
      setDraft((old) =>
        old && old.lectureId === lecture.id
          ? old
          : {
              lectureId: lecture.id,
              values: server.lesson,
              base: server,
              baseVersion: serverVersion,
            }
      );
    },

    /** Bỏ bản nháp, quay về thông tin trên máy chủ. */
    discard: () => setDraft(null),

    /** Giáo viên chọn giữ bản đang sửa: lần lưu tới sẽ ghi đè bản trên máy chủ. */
    keep() {
      if (!lecture || !server) return;
      setDraft((old) =>
        old && old.lectureId === lecture.id
          ? { ...old, base: server, baseVersion: serverVersion }
          : null
      );
    },

    /** Cập nhật mốc so sánh sau bước lưu đầu tiên để lưu tiếp nguồn mà vẫn giữ nháp nếu lỗi. */
    rebase(result: Lecture) {
      const next = snapshotFromLecture(result);
      setDraft((old) =>
        old && old.lectureId === result.id
          ? { ...old, base: next, baseVersion: result.content_version }
          : old
      );
    },

    /** Máy chủ đã nhận toàn bộ thay đổi. */
    saved: () => setDraft(null),
  };
}

export type LessonDraftState = ReturnType<typeof useLessonDraft>;
