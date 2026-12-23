"use client";

/** Bước Chuẩn bị của một bài đã tạo: xem và sửa thông tin tiết dạy. */
import React, { useEffect, useState } from "react";
import type { Lecture, Material } from "@lecture/design-system";
import { LessonFields } from "@/features/create-lecture/LessonFields";
import {
  lessonFromLecture,
  lessonToPayload,
} from "@/features/create-lecture/lesson-values";
import { MaterialInput } from "@/features/create-lecture/MaterialInput";
import { MissingInputs } from "@/features/create-lecture/MissingInputs";
import {
  defaultPages,
  pageRangeProblem,
  type PageSelection,
} from "@/features/create-lecture/page-range";
import { PageRangePicker } from "@/features/create-lecture/PageRangePicker";
import { readChosenPages } from "@/features/create-lecture/read-chosen-pages";
import { usePacks } from "@/features/subject-packs/use-packs";
import { listMaterials, updateLecture, uploadMaterial } from "@/lib/api";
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
  const [pages, setPages] = useState<PageSelection>({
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
            pageEnd: lecture.source_page_end ?? defaultPages(found.page_count).pageEnd,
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

  const paged = material !== null && material.page_count > 1;
  const rangeProblem = paged ? pageRangeProblem(pages, material.page_count) : null;

  const upload = (files: File[]) =>
    run(async () => {
      const uploaded = await uploadMaterial(token, files);
      setMaterial(uploaded);
      setPages(defaultPages(uploaded.page_count));
    });

  const save = () =>
    run(async () => {
      if (material && paged) setMaterial(await readChosenPages(token, material, pages));
      // Đổi sang tài liệu không chia trang thì máy chủ tự xóa khoảng trang cũ.
      const range = paged
        ? { source_page_start: pages.pageStart, source_page_end: pages.pageEnd }
        : {};
      state.setLecture(
        await updateLecture(token, lecture.id, {
          ...lessonToPayload(values),
          ...range,
          material_id: material?.id,
          content_version: lecture.content_version,
        })
      );
    });

  return (
    <Card>
      <CardContent className="space-y-4">
        {error && <Alert variant="danger">{error}</Alert>}
        <MissingInputs items={lecture.missing_inputs} />
        {state.estimate && (
          <p className="text-sm text-fg-secondary">
            Chi phí dự kiến: soạn slide {state.estimate.slides_cost} credit, làm thêm video{" "}
            {state.estimate.video_cost} credit.
          </p>
        )}
        <fieldset disabled={locked} className="space-y-4">
          <MaterialInput label="Đổi tài liệu" material={material} onFilesChange={upload} />
          {paged && <PageRangePicker material={material} pages={pages} onChange={setPages} />}
          <LessonFields values={values} packs={packs} onChange={setValues} />
          <Button type="button" loading={busy} disabled={rangeProblem !== null} onClick={save}>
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
