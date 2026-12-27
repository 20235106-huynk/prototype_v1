"use client";

/** Bước Chuẩn bị của một bài đã tạo: xem và sửa thông tin tiết dạy. */
import React, { useEffect, useRef, useState } from "react";
import type { Lecture, Material } from "@lecture/design-system";
import { CurriculumPicker } from "@/features/create-lecture/CurriculumPicker";
import { findMaterial } from "@/features/create-lecture/find-material";
import { LessonFields } from "@/features/create-lecture/LessonFields";
import { lessonToPayload } from "@/features/create-lecture/lesson-values";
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
import { isVersionConflict } from "@/features/create-lecture/use-draft";
import { useMaterialUpload } from "@/features/create-lecture/use-material-upload";
import { useRememberedPages } from "@/features/create-lecture/use-remembered-pages";
import { usePacks } from "@/features/subject-packs/use-packs";
import { errorMessage, updateLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button, Card, CardContent } from "@/ui";
import type { LectureState } from "./use-lecture";
import type { LessonDraftState } from "./use-lesson-draft";
import { writingWholeLecture } from "./writing";

export function PrepareStep({
  state,
  lecture,
  draft,
}: {
  state: LectureState;
  lecture: Lecture;
  draft: LessonDraftState;
}) {
  const { token } = useAuth();
  const { packs } = usePacks();
  const { values } = draft;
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
  /** Giáo viên đã chọn tài liệu hoặc khoảng trang khác mà chưa lưu: kết quả tải từ máy chủ không được đè lên. */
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
    draft.touch();
  };
  const uploader = useMaterialUpload(switchMaterial);
  const { upload, uploading, error: uploadError } = uploader;

  const chooseMaterial = (next: Material) => {
    uploader.cancel();
    switchMaterial(next);
  };

  const changePages = (next: PageSelection) => {
    sourceChosen.current = true;
    setPages(next);
    draft.touch();
  };

  /** Bỏ cả thay đổi ở tài liệu và khoảng trang bằng cách tải lại nguồn từ máy chủ. */
  const discard = () => {
    uploader.cancel();
    sourceChosen.current = false;
    draft.discard();
    setPages({
      pageStart: lecture.source_page_start ?? 1,
      pageEnd: lecture.source_page_end ?? 1,
    });
    setLoadAttempt((attempt) => attempt + 1);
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
      try {
        const result = await saveLesson(
          token,
          { ...lecture, content_version: draft.version },
          lessonToPayload(values)
        );
        const saved = result.lecture;
        setLostItemId(result.lostItemId);
        state.setLecture(saved);
        const rangeChanged =
          paged &&
          (pages.pageStart !== saved.source_page_start ||
            pages.pageEnd !== saved.source_page_end);
        const sourceChanged =
          material !== null && (material.id !== saved.material_id || rangeChanged);
        const needSource = material !== null && (sourceChanged || hasUnreadPages(material, pages));
        if (!needSource) {
          sourceChosen.current = false;
          draft.saved();
          return;
        }
        // Giữ bản nháp với mốc mới để nếu lưu nguồn lỗi thì không mất phần đang chọn.
        draft.rebase(saved);
        await saveSource(material, saved.content_version).catch(async (err) => {
          if (isVersionConflict(err)) await state.reload();
          throw new Error(
            `Đã lưu thông tin tiết dạy, nhưng chưa lưu được tài liệu và khoảng trang: ${errorMessage(err)}`
          );
        });
        draft.saved();
      } catch (err) {
        // Tải bản mới để hiện hai lựa chọn; phần đang sửa vẫn nằm trong bản nháp.
        if (isVersionConflict(err)) {
          await state.reload();
        }
        throw err;
      }
    });

  return (
    <Card>
      <CardContent className="space-y-4">
        {error && <Alert variant="danger">{error}</Alert>}
        {uploadError && <Alert variant="danger">{uploadError}</Alert>}
        {draft.conflicted && (
          <Alert variant="warning" title="Thông tin tiết dạy đã được đổi ở nơi khác">
            <p>
              Trong lúc bạn sửa, thông tin tiết dạy đã thay đổi ở nơi khác. Phần bạn đang sửa vẫn
              còn ở dưới và chưa được lưu.
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button type="button" size="sm" onClick={draft.keep}>
                Giữ bản đang sửa
              </Button>
              <Button type="button" size="sm" variant="secondary" onClick={discard}>
                Bỏ, xem bản mới
              </Button>
            </div>
          </Alert>
        )}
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
          {paged && <PageRangePicker material={material} pages={pages} onChange={changePages} />}
          <CurriculumPicker
            values={values}
            onChange={draft.change}
            material={material}
            pages={pages}
            onPagesChange={changePages}
            onLessonChange={setLesson}
            lostItemId={lostItemId}
          />
          <LessonFields values={values} packs={packs} onChange={draft.change} />
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              loading={busy || uploading}
              disabled={draft.conflicted || rangeProblem !== null}
              onClick={save}
            >
              Lưu thông tin
            </Button>
            {draft.edited && !draft.conflicted && (
              <Button type="button" variant="ghost" onClick={discard}>
                Bỏ thay đổi chưa lưu
              </Button>
            )}
          </div>
        </fieldset>
        {locked && (
          <p className="text-sm text-fg-muted">Hệ thống đang soạn, bạn chờ xong rồi sửa tiếp.</p>
        )}
      </CardContent>
    </Card>
  );
}
