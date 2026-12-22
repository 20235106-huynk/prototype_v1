"use client";

/** Tải danh sách bài giảng của giáo viên, mở hoặc xóa bài. */
import { useRouter } from "next/navigation";
import React, { useCallback, useEffect, useState } from "react";
import type { LectureSummary } from "@lecture/design-system";
import { deleteLecture, listLectures } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { LectureHistoryList } from "./LectureHistoryList";

export function LectureLibrary() {
  const { token } = useAuth();
  const router = useRouter();
  const [lectures, setLectures] = useState<LectureSummary[]>([]);
  const { error, run } = useAction();

  const load = useCallback(
    () => run(async () => setLectures(await listLectures(token))),
    [run, token]
  );

  useEffect(() => {
    load();
  }, [load]);

  const remove = (id: string) =>
    run(async () => {
      await deleteLecture(token, id);
      setLectures((prev) => prev.filter((lecture) => lecture.id !== id));
    });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Bài giảng của tôi</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {error && <Alert variant="danger">{error}</Alert>}
        <LectureHistoryList
          lectures={lectures}
          onSelect={(id) => router.push(`/lectures/${id}`)}
          onDelete={remove}
        />
      </CardContent>
    </Card>
  );
}
