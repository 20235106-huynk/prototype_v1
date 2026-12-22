"use client";

/** Form bước Chuẩn bị: chọn tài liệu, khoảng trang và thông tin tiết dạy. */
import React, { FormEvent, useState } from "react";
import type { Material, SubjectPackInfo } from "@lecture/design-system";
import { Alert, Button, FieldLabel, Input } from "@/ui";
import { LessonFields } from "./LessonFields";
import type { LessonValues } from "./lesson-values";
import { PageRangePicker } from "./PageRangePicker";

export interface PageSelection {
  pageStart: number;
  pageEnd: number;
}

function isImageFile(file: File): boolean {
  return file.type.startsWith("image/") || /\.(png|jpe?g|webp)$/i.test(file.name);
}

export function CreateLectureForm({
  packs,
  values,
  onChange,
  material,
  pages,
  onPagesChange,
  onFilesChange,
  busy,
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
  onFilesChange: (files: File[]) => void;
  busy: boolean;
  onSubmit: () => void;
  onManualOutline: () => void;
  onQuickCreate: () => void;
}) {
  const [fileHint, setFileHint] = useState<string | null>(null);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    onSubmit();
  }

  function handleFileInput(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    const files = Array.from(fileList);
    if (files.length > 1 && !files.every(isImageFile)) {
      setFileHint("Khi chọn nhiều file cùng lúc, vui lòng chỉ chọn ảnh chụp trang sách (.png, .jpg, .webp).");
      return;
    }
    setFileHint(null);
    onFilesChange(files);
  }

  // TODO(PR-FE-10): Tự lưu bản nháp để tải lại trang vẫn còn; hiện phần tài liệu còn thiếu so với
  //   tiêu chuẩn môn.
  // TODO(PR-PIPE-02): Tài liệu đang "processing" thì hỏi lại mỗi 2 giây, chờ "ready" mới đi tiếp.
  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      {/* TODO(PR-FE-03): Thêm công tắc "Tải file mới" / "Chọn tài liệu đã có"; hiện tên, số
          trang, dung lượng, nhãn OCR, trạng thái. */}
      <div>
        <FieldLabel htmlFor="material-file" hint="PDF, Word, PowerPoint, nhiều ảnh trang sách, văn bản">
          Tài liệu để soạn bài
        </FieldLabel>
        <Input
          id="material-file"
          type="file"
          multiple
          accept=".pdf,.docx,.pptx,.png,.jpg,.jpeg,.webp,.md,.txt"
          onChange={(e) => handleFileInput(e.target.files)}
          required
        />
        {fileHint && <Alert variant="warning" className="mt-2">{fileHint}</Alert>}
        {material && (
          <p className="mt-1 text-xs text-fg-muted">
            Đã nhận {material.filename} ({material.page_count} trang).
          </p>
        )}
      </div>

      {material && material.page_count > 1 && (
        <PageRangePicker
          pageCount={material.page_count}
          pageStart={pages.pageStart}
          pageEnd={pages.pageEnd}
          onChange={(pageStart, pageEnd) => onPagesChange({ pageStart, pageEnd })}
        />
      )}

      <LessonFields values={values} packs={packs} onChange={onChange} />

      <div className="flex flex-wrap justify-end gap-3">
        {/* TODO(PR-FE-10): Thay hộp hỏi của trình duyệt bằng hộp xác nhận chi phí rõ ràng. */}
        <Button
          type="button"
          variant="ghost"
          disabled={!material || busy}
          onClick={onManualOutline}
        >
          Tự viết dàn ý
        </Button>
        <Button
          type="button"
          variant="secondary"
          disabled={!material || busy}
          onClick={onQuickCreate}
        >
          Tạo nhanh
        </Button>
        <Button type="submit" size="lg" loading={busy} disabled={!material}>
          Tiếp tục đến dàn ý
        </Button>
      </div>
    </form>
  );
}
