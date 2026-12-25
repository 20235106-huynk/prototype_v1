"use client";

/** Form bước Chuẩn bị: chọn tài liệu, khoảng trang và thông tin tiết dạy. */
import React, { FormEvent } from "react";
import type { CurriculumItem, Material, SubjectPackInfo } from "@lecture/design-system";
import { Button } from "@/ui";
import { CurriculumPicker } from "./CurriculumPicker";
import { LessonFields } from "./LessonFields";
import type { LessonValues } from "./lesson-values";
import { MaterialSource } from "./MaterialSource";
import { pageRangeProblem, type PageSelection } from "./page-range";
import { PageRangePicker } from "./PageRangePicker";

export function CreateLectureForm({
  packs,
  values,
  onChange,
  material,
  pages,
  onPagesChange,
  onLessonChange,
  lostItemId,
  onFilesChange,
  onCancelUpload,
  onChooseMaterial,
  onMaterialUpdate,
  uploading,
  submitting,
  onSubmit,
  onManualOutline,
  onQuickCreate,
}: {
  packs: SubjectPackInfo[];
  values: LessonValues;
  onChange: (values: LessonValues) => void;
  material: Material | null;
  pages: PageSelection;
  onPagesChange: (pages: PageSelection) => void;
  onLessonChange: (item: CurriculumItem | null) => void;
  lostItemId: string | null;
  onFilesChange: (files: File[]) => void;
  onCancelUpload: () => void;
  onChooseMaterial: (material: Material) => void;
  onMaterialUpdate: (material: Material) => void;
  /** Đang tải file: chưa đi tiếp được nhưng vẫn gõ được thông tin. */
  uploading: boolean;
  /** Đang gửi: khóa cả form để nội dung không đổi giữa chừng. */
  submitting: boolean;
  onSubmit: () => void;
  onManualOutline: () => void;
  onQuickCreate: () => void;
}) {
  const busy = uploading || submitting;
  const paged = material !== null && material.page_count > 1;
  const canContinue =
    material !== null && !(paged && pageRangeProblem(pages, material.page_count));

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    onSubmit();
  }

  return (
    <form onSubmit={handleSubmit}>
      <fieldset disabled={submitting} className="space-y-5">
        <MaterialSource
          label="Tài liệu để soạn bài"
          material={material}
          uploading={uploading}
          onFilesChange={onFilesChange}
          onCancelUpload={onCancelUpload}
          onChoose={onChooseMaterial}
          onMaterialUpdate={onMaterialUpdate}
        />

        {paged && <PageRangePicker material={material} pages={pages} onChange={onPagesChange} />}

        <CurriculumPicker
          values={values}
          onChange={onChange}
          material={material}
          pages={pages}
          onPagesChange={onPagesChange}
          onLessonChange={onLessonChange}
          lostItemId={lostItemId}
        />

        <LessonFields values={values} packs={packs} onChange={onChange} />

        <div className="flex flex-wrap justify-end gap-3">
          <Button
            type="button"
            variant="ghost"
            disabled={!canContinue || busy}
            onClick={onManualOutline}
          >
            Tự viết dàn ý
          </Button>
          <Button
            type="button"
            variant="secondary"
            disabled={!canContinue || busy}
            onClick={onQuickCreate}
          >
            Tạo nhanh
          </Button>
          <Button type="submit" size="lg" loading={busy} disabled={!canContinue}>
            Tiếp tục đến dàn ý
          </Button>
        </div>
      </fieldset>
    </form>
  );
}
