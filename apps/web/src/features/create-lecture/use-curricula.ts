"use client";

/** Các chương trình đã duyệt, và bài đang gắn với form. */
import { useCallback, useEffect, useState } from "react";
import type { Curriculum, CurriculumDetail } from "@lecture/design-system";
import { ApiError, errorMessage, getCurriculum, listCurricula } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { ChosenLesson } from "./curriculum-fill";

export function useCurricula(itemId: string | null, curriculumId: string | null) {
  const { token } = useAuth();
  const [curricula, setCurricula] = useState<Curriculum[] | null>(null);
  const [details, setDetails] = useState<Record<string, CurriculumDetail>>({});
  const [error, setError] = useState("");
  /** Chương trình của bài đang gắn mà không mở được. gone: đã xóa hoặc không còn được xem. */
  const [unopened, setUnopened] = useState<{ id: string; gone: boolean } | null>(null);

  const loadDetail = useCallback(
    async (id: string) => {
      const detail = await getCurriculum(token, id);
      setDetails((current) => ({ ...current, [id]: detail }));
    },
    [token]
  );

  useEffect(() => {
    listCurricula(token)
      .then((all) => setCurricula(all.filter((c) => c.status === "ready")))
      .catch((err) => setError(errorMessage(err)));
  }, [token]);

  const linked = itemId !== null && curriculumId !== null ? details[curriculumId] : undefined;
  const item =
    linked?.status === "ready" ? linked.items.find((other) => other.id === itemId) : undefined;
  const chosen: ChosenLesson | null =
    linked && item ? { item, gradeLevel: linked.grade_level } : null;

  // Mở lại bài đã gắn từ trước: tải đúng chương trình của bài đó.
  const toOpen = itemId !== null && !linked ? curriculumId : null;
  useEffect(() => {
    if (!toOpen) return;
    let active = true;
    loadDetail(toOpen).catch((err) => {
      if (!active) return;
      const gone = err instanceof ApiError && err.status === 404;
      setUnopened({ id: toOpen, gone });
      if (!gone) setError(errorMessage(err));
    });
    return () => {
      active = false;
    };
  }, [toOpen, loadDetail]);

  const failed = toOpen !== null && unopened?.id === toOpen ? unopened : null;

  return {
    curricula,
    details,
    chosen,
    /** Đang tìm bài đã gắn: chưa biết ô nào do bài đó điền. */
    searching: toOpen !== null && failed === null,
    /** Bài đang gắn không còn trong chương trình đã duyệt nào. */
    missing: failed?.gone === true || (linked !== undefined && chosen === null),
    error,
    openCurriculum: (id: string) => {
      setError("");
      loadDetail(id).catch((err) => setError(errorMessage(err)));
    },
  };
}
