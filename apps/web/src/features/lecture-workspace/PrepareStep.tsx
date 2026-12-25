"use client";

/** Bước Chuẩn bị của một bài đã tạo: xem và sửa thông tin tiết dạy. */
import React, { useEffect, useRef, useState } from "react";
import type { Lecture, Material } from "@lecture/design-system";
import { CurriculumPicker } from "@/features/create-lecture/CurriculumPicker";
import { findMaterial } from "@/features/create-lecture/find-material";
import { LessonFields } from "@/features/create-lecture/LessonFields";
import {
  lessonFromLecture,
  lessonToPayload,
} from "@/features/create-lecture/lesson-values";
import { MaterialSource } from "@/features/create-lecture/MaterialSource";
import { MissingInputs } from "@/features/create-lecture/MissingInputs";
import {
  defaultPages,
  hasUnreadPages,
  pageRangeProblem,
  type PageSelection,
} from "@/features/create-lecture/page-range";
import { PageRangePicker } from "@/features/create-lecture/PageRangePicker";
import { readChosenPages } from "@/features/create-lecture/read-chosen-pages";
import { saveLesson } from "@/features/create-lecture/save-lesson";
import { useMaterialUpload } from "@/features/create-lecture/use-material-upload";
import { useRememberedPages } from "@/features/create-lecture/use-remembered-pages";
import { usePacks } from "@/features/subject-packs/use-packs";
import { errorMessage, updateLecture } from "@/lib/api";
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
  /** Bài có tài liệu nhưng không tìm thấy trong danh sách máy chủ trả về. */
  const [materialNotFound, setMaterialNotFound] = useState(false);
  /** Chưa hỏi được máy chủ (ví dụ mất mạng), nên chưa biết tài liệu còn hay không. */
  const [materialError, setMaterialError] = useState("");
  const [loadAttempt, setLoadAttempt] = useState(0);
  /** Bài trong chương trình mà lần lưu vừa rồi không gắn được. */
  const [lostItemId, setLostItemId] = useState<string | null>(null);
  const [pages, setPages] = useState<PageSelection>({
    pageStart: lecture.source_page_start ?? 1,
    pageEnd: lecture.source_page_end ?? 1,
  });
  /** Giáo viên đã chọn tài liệu khác mà chưa lưu: kết quả tìm tài liệu cũ không được đè lên. */
  const sourceChosen = useRef(false);
  const { busy, error, run } = useAction();
  const locked = writingWholeLecture(lecture);

  useEffect(() => {
    let active = true;
    setMaterialNotFound(false);
    setMaterialError("");
    findMaterial(token, lecture.material_id)
      .then((found) => {
        if (!active || sourceChosen.current) return;
        setMaterial(found);
        setMaterialNotFound(Boolean(lecture.material_id) && found === null);
        if (found) {
          setPages({
            pageStart: lecture.source_page_start ?? 1,
            pageEnd: lecture.source_page_end ?? defaultPages(found.page_count).pageEnd,
          });
        }
      })
      .catch((err) => {
        if (!active || sourceChosen.current) return;
        setMaterial(null);
        setMaterialError(errorMessage(err));
      });
    return () => {
      active = false;
    };
  }, [
    lecture.material_id,
    lecture.source_page_end,
    lecture.source_page_start,
    token,
    loadAttempt,
  ]);

  const paged = material !== null && material.page_count > 1;
  const rangeProblem = paged ? pageRangeProblem(pages, material.page_count) : null;

  const { material_id: savedId, source_page_start: start, source_page_end: end } = lecture;
  const { pagesFor, setLesson } = useRememberedPages(
    material,
    pages,
    savedId && start && end
      ? { materialId: savedId, pages: { pageStart: start, pageEnd: end } }
      : undefined
  );
  const switchMaterial = (next: Material) => {
    sourceChosen.current = true;
    setMaterial(next);
    setPages(pagesFor(next));
  };
  const uploader = useMaterialUpload(switchMaterial);
  const { upload, uploading, error: uploadError } = uploader;

  const chooseMaterial = (next: Material) => {
    uploader.cancel();
    switchMaterial(next);
  };

  const updateMaterial = (next: Material) => {
    setMaterial((current) => (current?.id === next.id ? next : current));
    // Có chữ rồi thì bài mới biết tài liệu còn thiếu gì.
    if (next.indexing_status === "ready") state.reload();
  };

  /**
   * Gọi đọc trang trước rồi mới đổi nguồn. Máy chủ còn đang đọc nền thì vẫn lưu nguồn ngay, để rời
   * trang không mất lựa chọn; dàn ý không chạy được cho tới khi đọc xong.
   */
  const saveSource = async (source: Material, contentVersion: number) => {
    setMaterial(await readChosenPages(token, source, pages));
    // Đổi sang tài liệu không chia trang thì máy chủ tự xóa khoảng trang cũ.
    const range = paged
      ? { source_page_start: pages.pageStart, source_page_end: pages.pageEnd }
      : {};
    const updated = await updateLecture(token, lecture.id, {
      material_id: source.id,
      ...range,
      content_version: contentVersion,
    });
    sourceChosen.current = false;
    state.setLecture(updated);
  };

  const save = () =>
    run(async () => {
      const result = await saveLesson(token, lecture, lessonToPayload(values));
      const saved = result.lecture;
      setLostItemId(result.lostItemId);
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
        {!material && materialNotFound && (
          <Alert variant="warning" title="Chưa mở được tài liệu của bài này">
            Bài dùng một tài liệu cũ không còn trong danh sách gần đây. Tài liệu vẫn được giữ trong
            bài và bạn vẫn sửa, lưu được thông tin tiết dạy. Muốn đổi khoảng trang hoặc đọc thêm
            trang thì bạn chọn lại file bên dưới.
          </Alert>
        )}
        {!material && materialError && (
          <Alert variant="danger" title="Chưa tải được tài liệu của bài này">
            <p>{materialError} Tài liệu vẫn được giữ trong bài.</p>
            <Button
              type="button"
              size="sm"
              variant="secondary"
              className="mt-2"
              onClick={() => setLoadAttempt((attempt) => attempt + 1)}
            >
              Thử lại
            </Button>
          </Alert>
        )}
        <MissingInputs items={lecture.missing_inputs} />
        {state.estimate && (
          <p className="text-sm text-fg-secondary">
            Chi phí dự kiến: soạn slide {state.estimate.slides_cost} credit, làm thêm video{" "}
            {state.estimate.video_cost} credit.
          </p>
        )}
        <fieldset disabled={locked || busy} className="space-y-4">
          <MaterialSource
            label="Đổi tài liệu"
            material={material}
            uploading={uploading}
            onFilesChange={upload}
            onCancelUpload={uploader.cancel}
            onChoose={chooseMaterial}
            onMaterialUpdate={updateMaterial}
          />
          {paged && <PageRangePicker material={material} pages={pages} onChange={setPages} />}
          <CurriculumPicker
            values={values}
            onChange={setValues}
            material={material}
            pages={pages}
            onPagesChange={setPages}
            onLessonChange={setLesson}
            lostItemId={lostItemId}
          />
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
