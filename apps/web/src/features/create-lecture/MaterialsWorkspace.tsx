"use client";

/** Khung trang Tài liệu dùng chung cho cả tạo bài mới và sửa bài đã tạo. */
import React, { useEffect, useState } from "react";
import type { CurriculumItem, Material, SubjectPackInfo } from "@lecture/design-system";
import { Button, EditorColumns } from "@/ui";
import { CurriculumPicker } from "./CurriculumPicker";
import { LessonFields } from "./LessonFields";
import type { LessonValues } from "./lesson-values";
import { MaterialsPageList } from "./MaterialsPageList";
import { MaterialsViewer } from "./MaterialsViewer";
import type { PageSelection } from "./page-range";
import { ReviewOutlineChoice } from "./ReviewOutlineChoice";

export function MaterialsWorkspace({
  packs,
  values,
  material,
  pages,
  uploading,
  disabled = false,
  lostItemId,
  reviewOutline,
  banners,
  footerActions,
  onChange,
  onFilesChange,
  onCancelUpload,
  onChooseMaterial,
  onMaterialUpdate,
  onPagesChange,
  onLessonChange,
  onReviewOutlineChange,
}: {
  packs: SubjectPackInfo[];
  values: LessonValues;
  material: Material | null;
  pages: PageSelection;
  uploading: boolean;
  disabled?: boolean;
  lostItemId: string | null;
  reviewOutline: boolean;
  /** Cảnh báo đầu trang (lỗi, xung đột 409, thiếu nội dung...). */
  banners?: React.ReactNode;
  /** Trạng thái và các nút ở chân trang bên phải. */
  footerActions: React.ReactNode;
  onChange: (values: LessonValues) => void;
  onFilesChange: (files: File[]) => void;
  onCancelUpload: () => void;
  onChooseMaterial: (material: Material) => void;
  onMaterialUpdate: (material: Material) => void;
  onPagesChange: (pages: PageSelection) => void;
  onLessonChange: (item: CurriculumItem | null) => void;
  onReviewOutlineChange: (checked: boolean) => void;
}) {
  const [viewPage, setViewPage] = useState(pages.pageStart || 1);
  /** null: giáo viên chưa bấm nút, khung tự mở khi bài đang gắn với chương trình. */
  const [curriculumOpen, setCurriculumOpen] = useState<boolean | null>(null);

  const paged = material !== null && material.page_count > 1;
  const materialId = material?.id ?? null;
  const pageCount = material?.page_count ?? 1;

  // Đổi tài liệu thì nhảy về trang đầu của khoảng chọn.
  useEffect(() => {
    setViewPage(Math.min(Math.max(1, pages.pageStart || 1), pageCount));
  }, [materialId, pageCount]);

  // Giữ viewPage luôn nằm trong số trang của file.
  const safeViewPage = Math.min(Math.max(1, viewPage), pageCount);

  const showCurriculum =
    curriculumOpen ?? (values.curriculumItemId !== null || lostItemId !== null);

  return (
    <div className="flex flex-1 flex-col lg:min-h-0">
      {banners && (
        <div className="shrink-0 space-y-2 border-b border-border bg-canvas px-4 py-2.5 empty:hidden">
          {banners}
        </div>
      )}

      <EditorColumns
        fit
        settingsWidth="wide"
        list={
          paged ? (
            <MaterialsPageList
              pageCount={material.page_count}
              pages={pages}
              viewPage={safeViewPage}
              onSelectPage={setViewPage}
            />
          ) : undefined
        }
        settings={
          <LessonFields
            values={values}
            packs={packs}
            disabled={disabled}
            onChange={onChange}
            curriculumAction={
              <Button
                type="button"
                size="sm"
                variant="secondary"
                disabled={disabled}
                onClick={() => setCurriculumOpen(!showCurriculum)}
              >
                {showCurriculum ? "Ẩn chương trình" : "Lấy từ chương trình"}
              </Button>
            }
            curriculumPanel={
              showCurriculum ? (
                <div className="rounded-xl border border-border bg-canvas-subtle p-3">
                  <CurriculumPicker
                    values={values}
                    onChange={onChange}
                    material={material}
                    pages={pages}
                    onPagesChange={(next) => {
                      onPagesChange(next);
                      setViewPage(next.pageStart);
                    }}
                    onLessonChange={onLessonChange}
                    lostItemId={lostItemId}
                  />
                </div>
              ) : undefined
            }
          />
        }
      >
        <MaterialsViewer
          material={material}
          pages={pages}
          viewPage={safeViewPage}
          uploading={uploading}
          disabled={disabled}
          onFilesChange={onFilesChange}
          onCancelUpload={onCancelUpload}
          onChooseMaterial={onChooseMaterial}
          onMaterialUpdate={onMaterialUpdate}
          onPagesChange={onPagesChange}
          onViewPageChange={setViewPage}
        />
      </EditorColumns>

      <footer className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-border bg-surface px-4 py-2.5">
        <ReviewOutlineChoice checked={reviewOutline} onChange={onReviewOutlineChange} />
        <div className="flex flex-wrap items-center gap-2.5">{footerActions}</div>
      </footer>
    </div>
  );
}
