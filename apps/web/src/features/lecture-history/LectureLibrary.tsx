"use client";

/** Tải danh sách bài giảng của giáo viên, mở hoặc xóa bài. */
import { useRouter } from "next/navigation";
import React, { useCallback, useEffect, useRef, useState } from "react";
import type { LectureSummary } from "@lecture/design-system";
import { usePacks } from "@/features/subject-packs/use-packs";
import { deleteLecture, errorMessage, listLectures } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { LectureHistoryList } from "./LectureHistoryList";
import { subjectName } from "./lecture-search";

export function LectureLibrary() {
  const { token } = useAuth();
  const router = useRouter();
  const { packs } = usePacks();
  const [lectures, setLectures] = useState<LectureSummary[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const loadSeqRef = useRef(0);

  const load = useCallback(
    async ({ keepError = false } = {}) => {
      const seq = ++loadSeqRef.current;
      if (!keepError) {
        setError("");
      }
      setLoading(true);
      try {
        const items = await listLectures(token);
        if (seq === loadSeqRef.current) {
          setLectures(items);
        }
      } catch (err) {
        if (seq === loadSeqRef.current && !keepError) {
          setError(errorMessage(err));
        }
      } finally {
        if (seq === loadSeqRef.current) {
          setLoading(false);
        }
      }
    },
    [token]
  );

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") {
        load();
      }
    };
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => document.removeEventListener("visibilitychange", onVisibilityChange);
  }, [load]);

  const remove = async (id: string) => {
    setDeletingId(id);
    setError("");
    try {
      await deleteLecture(token, id);
      // Bỏ qua các lần tải danh sách đang bay về để bài vừa xóa không hiện lại.
      loadSeqRef.current += 1;
      setLectures((prev) => (prev ? prev.filter((lecture) => lecture.id !== id) : prev));
    } catch (err) {
      setError(errorMessage(err));
      await load({ keepError: true });
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Bài giảng của tôi</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {error && <Alert variant="danger">{error}</Alert>}
        <LectureHistoryList
          lectures={lectures ?? []}
          subjectName={(packId) => subjectName(packs, packId)}
          loading={loading && lectures === null}
          loadFailed={lectures === null && !loading && Boolean(error)}
          deletingId={deletingId}
          onSelect={(id) => router.push(`/lectures/${id}`)}
          onDelete={remove}
        />
      </CardContent>
    </Card>
  );
}
