"use client";

/** Các chương trình đã duyệt, và bài đang gắn với form. */
import { useCallback, useEffect, useState } from "react";
import type { Curriculum, CurriculumDetail } from "@lecture/design-system";
import { errorMessage, getCurriculum, listCurricula } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { ChosenLesson } from "./curriculum-fill";

export function useCurricula(itemId: string | null) {
  const { token } = useAuth();
  const [curricula, setCurricula] = useState<Curriculum[] | null>(null);
  const [details, setDetails] = useState<Record<string, CurriculumDetail>>({});
  const [error, setError] = useState("");

  const loadDetail = useCallback(
    async (id: string) => {
      const detail = await getCurriculum(token, id);
      setDetails((current) => ({ ...current, [id]: detail }));
      return detail;
    },
    [token]
  );

  useEffect(() => {
    listCurricula(token)
      .then((all) => setCurricula(all.filter((c) => c.status === "ready")))
      .catch((err) => setError(errorMessage(err)));
  }, [token]);

  let chosen: ChosenLesson | null = null;
  for (const detail of Object.values(details)) {
    const item = detail.items.find((i) => i.id === itemId);
    if (item) chosen = { item, gradeLevel: detail.grade_level };
  }

  // Mở lại bài nháp chỉ có mã bài: máy chủ không cho tra ngược, nên mở lần lượt từng chương trình.
  const searching = itemId !== null && chosen === null && curricula !== null;
  const [notFound, setNotFound] = useState<string | null>(null);
  useEffect(() => {
    if (!searching) return;
    let active = true;
    (async () => {
      for (const curriculum of curricula!) {
        const detail = await loadDetail(curriculum.id);
        if (!active || detail.items.some((i) => i.id === itemId)) return;
      }
      setNotFound(itemId);
    })().catch((err) => active && setError(errorMessage(err)));
    return () => {
      active = false;
    };
  }, [searching, curricula, itemId, loadDetail]);

  return {
    curricula,
    details,
    chosen,
    /** Bài đang gắn không còn trong chương trình đã duyệt nào. */
    missing: itemId !== null && chosen === null && notFound === itemId,
    error,
    openCurriculum: (id: string) => {
      setError("");
      loadDetail(id).catch((err) => setError(errorMessage(err)));
    },
  };
}
