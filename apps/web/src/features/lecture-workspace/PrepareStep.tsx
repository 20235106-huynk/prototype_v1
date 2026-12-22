"use client";

/** Bước Chuẩn bị của một bài đã tạo: xem và sửa thông tin tiết dạy. */
import React, { useState } from "react";
import type { Lecture } from "@lecture/design-system";
import { LessonFields } from "@/features/create-lecture/LessonFields";
import {
  lessonFromLecture,
  lessonToPayload,
} from "@/features/create-lecture/lesson-values";
import { usePacks } from "@/features/subject-packs/use-packs";
import { updateLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button, Card, CardContent } from "@/ui";
import type { LectureState } from "./use-lecture";
import { writingContent } from "./writing";

export function PrepareStep({ state, lecture }: { state: LectureState; lecture: Lecture }) {
  const { token } = useAuth();
  const { packs } = usePacks();
  const [values, setValues] = useState(() => lessonFromLecture(lecture));
  const { busy, error, run } = useAction();

  const save = () =>
    run(async () => {
      state.setLecture(
        await updateLecture(token, lecture.id, {
          ...lessonToPayload(values),
          content_version: lecture.content_version,
        })
      );
    });

  return (
    <Card>
      <CardContent className="space-y-4">
        {error && <Alert variant="danger">{error}</Alert>}
        {lecture.missing_inputs.length > 0 && (
          <Alert variant="warning" title="Tài liệu còn thiếu">
            {lecture.missing_inputs.join(", ")}. Bạn vẫn soạn tiếp được.
          </Alert>
        )}
        {state.estimate && (
          <p className="text-sm text-fg-secondary">
            Chi phí dự kiến: soạn slide {state.estimate.slides_cost} credit, làm thêm video{" "}
            {state.estimate.video_cost} credit.
          </p>
        )}
        <fieldset disabled={writingContent(lecture)} className="space-y-4">
          <LessonFields values={values} packs={packs} onChange={setValues} />
          <Button type="button" loading={busy} onClick={save}>
            Lưu thông tin
          </Button>
        </fieldset>
        {writingContent(lecture) && (
          <p className="text-sm text-fg-muted">Hệ thống đang soạn, bạn chờ xong rồi sửa tiếp.</p>
        )}
      </CardContent>
    </Card>
  );
}
