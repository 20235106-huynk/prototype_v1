"use client";

/** Bước Chuẩn bị của một bài đã tạo: xem và sửa thông tin tiết dạy. */
import React, { useEffect, useState } from "react";
import type { Lecture, Material } from "@lecture/design-system";
import { LessonFields } from "@/features/create-lecture/LessonFields";
import {
  lessonFromLecture,
  lessonToPayload,
} from "@/features/create-lecture/lesson-values";
import { PageRangePicker } from "@/features/create-lecture/PageRangePicker";
import { usePacks } from "@/features/subject-packs/use-packs";
import { listMaterials, updateLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button, Card, CardContent } from "@/ui";
import type { LectureState } from "./use-lecture";
import { writingWholeLecture } from "./writing";

export function PrepareStep({ state, lecture }: { state: LectureState; lecture: Lecture }) {
  const { token } = useAuth();
  const { packs } = usePacks();
  const [values, setValues] = useState(() => lessonFromLecture(lecture));
  const [material, setMaterial] = useState<Material | null>(null);
  const [pages, setPages] = useState({
    pageStart: lecture.source_page_start ?? 1,
    pageEnd: lecture.source_page_end ?? 1,
  });
  const { busy, error, run } = useAction();
  const locked = writingWholeLecture(lecture);

  useEffect(() => {
    if (!lecture.material_id) {
      setMaterial(null);
      return;
    }
    let active = true;
    listMaterials(token)
      .then((items) => {
        if (!active) return;
        const found = items.find((item) => item.id === lecture.material_id) ?? null;
        setMaterial(found);
        if (found) {
          setPages({
            pageStart: lecture.source_page_start ?? 1,
            pageEnd: lecture.source_page_end ?? Math.min(found.page_count, 30),
          });
        }
      })
      .catch(() => {
        if (active) setMaterial(null);
      });
    return () => {
      active = false;
    };
  }, [lecture.material_id, lecture.source_page_end, lecture.source_page_start, token]);

  const save = () =>
    run(async () => {
      state.setLecture(
        await updateLecture(token, lecture.id, {
          ...lessonToPayload(values),
          source_page_start: material && material.page_count > 1 ? pages.pageStart : lecture.source_page_start,
          source_page_end: material && material.page_count > 1 ? pages.pageEnd : lecture.source_page_end,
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
        <fieldset disabled={locked} className="space-y-4">
          {material && material.page_count > 1 && (
            <PageRangePicker
              pageCount={material.page_count}
              pageStart={pages.pageStart}
              pageEnd={pages.pageEnd}
              onChange={(pageStart, pageEnd) => setPages({ pageStart, pageEnd })}
            />
          )}
          <LessonFields values={values} packs={packs} onChange={setValues} />
          <Button type="button" loading={busy} onClick={save}>
            Lưu thông tin
          </Button>
        </fieldset>
        {locked && (
          <p className="text-sm text-fg-muted">Hệ thống đang soạn, bạn chờ xong rồi sửa tiếp.</p>
        )}
      </CardContent>
    </Card>
  );
}
