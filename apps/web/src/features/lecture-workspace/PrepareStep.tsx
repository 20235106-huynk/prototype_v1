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
  hasUnreadPages,
  pageRangeProblem,
  type PageSelection,
} from "@/features/create-lecture/page-range";
import { PageRangePicker } from "@/features/create-lecture/PageRangePicker";
import { readChosenPages } from "@/features/create-lecture/read-chosen-pages";
import { useMaterialUpload } from "@/features/create-lecture/use-material-upload";
import { usePacks } from "@/features/subject-packs/use-packs";
import { errorMessage, listMaterials, updateLecture } from "@/lib/api";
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

  const { upload, uploading, error: uploadError } = useMaterialUpload((uploaded) => {
    setMaterial(uploaded);
    setPages(defaultPages(uploaded.page_count));
  });

  /** Đọc đủ trang rồi mới đổi nguồn, để dàn ý không chạy trên khoảng trang mới đọc một phần. */
  const saveSource = async (source: Material, contentVersion: number) => {
    setMaterial(await readChosenPages(token, source, pages));
    // Đổi sang tài liệu không chia trang thì máy chủ tự xóa khoảng trang cũ.
    const range = paged
      ? { source_page_start: pages.pageStart, source_page_end: pages.pageEnd }
      : {};
    state.setLecture(
      await updateLecture(token, lecture.id, {
        material_id: source.id,
        ...range,
        content_version: contentVersion,
      })
    );
  };

  const save = () =>
    run(async () => {
      const saved = await updateLecture(token, lecture.id, {
        ...lessonToPayload(values),
        content_version: lecture.content_version,
      });
      state.setLecture(saved);
      if (!material) return;
      const rangeChanged =
        paged &&
        (pages.pageStart !== saved.source_page_start || pages.pageEnd !== saved.source_page_end);
      const sourceChanged = material.id !== saved.material_id || rangeChanged;
      if (!sourceChanged && !hasUnreadPages(material, pages)) return;
      await saveSource(material, saved.content_version).catch((err) => {
        throw new Error(
          `Đã lưu thông tin tiết dạy, nhưng chưa lưu được tài liệu và khoảng trang: ${errorMessage(err)}`
        );
      });
    });

  return (
    <Card>
      <CardContent className="space-y-4">
        {error && <Alert variant="danger">{error}</Alert>}
        {uploadError && <Alert variant="danger">{uploadError}</Alert>}
        <MissingInputs items={lecture.missing_inputs} />
        {state.estimate && (
          <p className="text-sm text-fg-secondary">
            Chi phí dự kiến: soạn slide {state.estimate.slides_cost} credit, làm thêm video{" "}
            {state.estimate.video_cost} credit.
          </p>
        )}
        <fieldset disabled={locked || busy} className="space-y-4">
          <MaterialInput label="Đổi tài liệu" material={material} onFilesChange={upload} />
          {paged && <PageRangePicker material={material} pages={pages} onChange={setPages} />}
          <LessonFields values={values} packs={packs} onChange={setValues} />
          <Button
            type="button"
            loading={busy || uploading}
            disabled={rangeProblem !== null}
            onClick={save}
          >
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
