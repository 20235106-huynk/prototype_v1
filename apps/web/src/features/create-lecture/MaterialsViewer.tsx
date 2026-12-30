"use client";

/** Cột giữa trang Tài liệu: chỗ kéo thả + học liệu cũ khi chưa có file, hoặc trang sách và khoảng trang. */
import React, { useRef, useState } from "react";
import type { Material } from "@lecture/design-system";
import { Alert, Button, Input } from "@/ui";
import { describeMaterial, pageCountLabel } from "./describe-material";
import { MaterialPicker } from "./MaterialPicker";
import { MaterialReading } from "./MaterialReading";
import { PagePreview } from "./PagePreview";
import {
  canPreview,
  MAX_PAGES,
  pageRangeProblem,
  type PageSelection,
} from "./page-range";

function isImageFile(file: File): boolean {
  return file.type.startsWith("image/") || /\.(png|jpe?g|webp)$/i.test(file.name);
}

export function MaterialsViewer({
  material,
  pages,
  viewPage,
  uploading,
  disabled,
  onFilesChange,
  onCancelUpload,
  onChooseMaterial,
  onMaterialUpdate,
  onPagesChange,
  onViewPageChange,
}: {
  material: Material | null;
  pages: PageSelection;
  viewPage: number;
  uploading: boolean;
  disabled?: boolean;
  onFilesChange: (files: File[]) => void;
  onCancelUpload: () => void;
  onChooseMaterial: (material: Material) => void;
  onMaterialUpdate: (material: Material) => void;
  onPagesChange: (pages: PageSelection) => void;
  onViewPageChange: (page: number) => void;
}) {
  const [pickingNew, setPickingNew] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [fileHint, setFileHint] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);

  const showDropzone = material === null || pickingNew;
  const paged = material !== null && material.page_count > 1;
  const rangeProblem = paged ? pageRangeProblem(pages, material.page_count) : null;

  const submitFiles = (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    const files = Array.from(fileList);
    if (files.length > 1 && !files.every(isImageFile)) {
      setFileHint(
        "Khi chọn nhiều file cùng lúc, bạn chỉ chọn ảnh chụp trang sách (.png, .jpg, .webp)."
      );
      return;
    }
    setFileHint("");
    setPickingNew(false);
    onFilesChange(files);
  };

  const handleChoose = (chosen: Material) => {
    setPickingNew(false);
    setFileHint("");
    onChooseMaterial(chosen);
  };

  const handleCancelUpload = () => {
    onCancelUpload();
    if (fileInputRef.current) fileInputRef.current.value = "";
    if (imageInputRef.current) imageInputRef.current.value = "";
  };

  const setStartHere = () => {
    if (!material) return;
    const pageStart = viewPage;
    let pageEnd = Math.max(pages.pageEnd, pageStart);
    if (pageEnd - pageStart >= MAX_PAGES) pageEnd = pageStart + MAX_PAGES - 1;
    onPagesChange({ pageStart, pageEnd: Math.min(pageEnd, material.page_count) });
  };

  const setEndHere = () => {
    if (!material) return;
    const pageEnd = viewPage;
    let pageStart = Math.min(pages.pageStart, pageEnd);
    if (pageEnd - pageStart >= MAX_PAGES) pageStart = pageEnd - MAX_PAGES + 1;
    onPagesChange({ pageStart: Math.max(1, pageStart), pageEnd });
  };

  if (showDropzone) {
    return (
      <div className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center gap-3 py-2 lg:min-h-0">
        {material && (
          <div className="flex items-center justify-between gap-2">
            <span className="truncate text-sm text-fg-secondary">
              Đang dùng: <strong className="text-fg">{material.filename}</strong>
            </span>
            <Button
              type="button"
              size="sm"
              variant="secondary"
              onClick={() => setPickingNew(false)}
            >
              Quay lại tài liệu đang chọn
            </Button>
          </div>
        )}

        <div
          onDragOver={(e) => {
            e.preventDefault();
            if (!disabled) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            if (!disabled) submitFiles(e.dataTransfer.files);
          }}
          className={`rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
            dragging
              ? "border-brand-text bg-brand-subtle"
              : "border-border-strong bg-surface"
          }`}
        >
          <h2 className="text-lg font-semibold text-fg">Kéo tài liệu vào đây</h2>
          <input
            ref={fileInputRef}
            id="material-file"
            type="file"
            multiple
            disabled={disabled}
            accept=".pdf,.docx,.pptx,.png,.jpg,.jpeg,.webp,.md,.txt"
            onChange={(e) => submitFiles(e.target.files)}
            className="sr-only"
          />
          <input
            ref={imageInputRef}
            type="file"
            multiple
            disabled={disabled}
            accept="image/png,image/jpeg,image/webp"
            onChange={(e) => submitFiles(e.target.files)}
            className="sr-only"
          />
          <div className="mt-3 flex flex-wrap justify-center gap-2">
            <Button
              type="button"
              variant="secondary"
              disabled={disabled}
              onClick={() => fileInputRef.current?.click()}
            >
              Chọn file từ máy
            </Button>
            <Button
              type="button"
              variant="secondary"
              disabled={disabled}
              onClick={() => imageInputRef.current?.click()}
            >
              Chụp hoặc chọn ảnh
            </Button>
          </div>
          <p className="mt-2.5 text-xs text-fg-muted">
            PDF, Word, PowerPoint hoặc ảnh. Tối đa 25 MB.
          </p>
          {uploading && (
            <div className="mt-3 flex items-center justify-center gap-2">
              <span role="status" className="text-sm text-fg-secondary">
                Đang tải file lên và đọc chữ...
              </span>
              <Button type="button" size="sm" variant="secondary" onClick={handleCancelUpload}>
                Hủy tải
              </Button>
            </div>
          )}
          {fileHint && (
            <Alert variant="warning" className="mt-3 text-left">
              {fileHint}
            </Alert>
          )}
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto rounded-xl border border-border bg-surface p-3">
          <MaterialPicker selected={material} onChoose={handleChoose} />
        </div>
      </div>
    );
  }

  const selectedCount = Math.max(0, pages.pageEnd - pages.pageStart + 1);

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-2.5">
      <div className="flex shrink-0 items-center gap-2 rounded-xl border border-border bg-surface px-3 py-2">
        <p role="status" className="min-w-0 flex-1 truncate text-sm text-fg-secondary">
          Đang dùng: <strong className="text-fg">{material.filename}</strong>
        </p>
        <span className="shrink-0 text-xs text-fg-muted">{pageCountLabel(material)}</span>
        <Button
          type="button"
          size="sm"
          variant="secondary"
          disabled={disabled}
          onClick={() => setPickingNew(true)}
        >
          Đổi file
        </Button>
      </div>

      {uploading && (
        <div className="flex shrink-0 items-center justify-between gap-2 rounded-xl border border-border bg-surface px-3 py-2 text-sm text-fg-secondary">
          <span role="status">Đang tải file lên và đọc chữ...</span>
          <Button type="button" size="sm" variant="secondary" onClick={handleCancelUpload}>
            Hủy tải
          </Button>
        </div>
      )}

      <MaterialReading key={material.id} material={material} onUpdate={onMaterialUpdate} />

      {paged ? (
        <>
          <div className="flex shrink-0 flex-wrap items-center gap-2 text-sm text-fg">
            <label htmlFor="page-start" className="text-fg-secondary">
              Từ trang
            </label>
            <Input
              id="page-start"
              type="number"
              min={1}
              max={material.page_count}
              value={pages.pageStart || ""}
              disabled={disabled}
              onChange={(e) => {
                const next = Number(e.target.value);
                onPagesChange({ pageStart: next, pageEnd: pages.pageEnd });
                if (next >= 1 && next <= material.page_count) onViewPageChange(next);
              }}
              className="!w-16 !px-2 !py-1 text-center"
            />
            <label htmlFor="page-end" className="text-fg-secondary">
              đến
            </label>
            <Input
              id="page-end"
              type="number"
              min={1}
              max={material.page_count}
              value={pages.pageEnd || ""}
              disabled={disabled}
              onChange={(e) => {
                const next = Number(e.target.value);
                onPagesChange({ pageStart: pages.pageStart, pageEnd: next });
                if (next >= 1 && next <= material.page_count) onViewPageChange(next);
              }}
              className="!w-16 !px-2 !py-1 text-center"
            />
            <span className="text-xs text-fg-muted">
              {selectedCount} trang, tối đa {MAX_PAGES}
            </span>
          </div>

          {rangeProblem && <Alert variant="warning">{rangeProblem}</Alert>}

          <div className="flex min-h-48 flex-1 items-center justify-center gap-2 overflow-hidden">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              aria-label="Trang trước"
              disabled={viewPage <= 1}
              onClick={() => onViewPageChange(Math.max(1, viewPage - 1))}
              className="!h-10 !w-10 shrink-0 !rounded-full !p-0 text-lg"
            >
              ‹
            </Button>
            <div className="flex h-full min-h-0 flex-1 items-center justify-center overflow-hidden">
              {canPreview(material.filename) ? (
                <PagePreview materialId={material.id} page={viewPage} fit />
              ) : (
                <div className="flex aspect-[3/4] max-h-full max-w-full flex-col items-center justify-center rounded-lg border border-border bg-surface p-6 text-center shadow-card">
                  <p className="text-base font-semibold text-fg">
                    Trang {viewPage} / {material.page_count}
                  </p>
                  <p className="mt-1 text-xs text-fg-muted">{material.filename}</p>
                </div>
              )}
            </div>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              aria-label="Trang sau"
              disabled={viewPage >= material.page_count}
              onClick={() => onViewPageChange(Math.min(material.page_count, viewPage + 1))}
              className="!h-10 !w-10 shrink-0 !rounded-full !p-0 text-lg"
            >
              ›
            </Button>
          </div>

          <div className="flex shrink-0 flex-wrap justify-center gap-2">
            <Button
              type="button"
              size="sm"
              variant={viewPage === pages.pageStart ? "outline" : "secondary"}
              disabled={disabled}
              onClick={setStartHere}
              className={
                viewPage === pages.pageStart
                  ? "!border-brand-text !bg-brand-subtle !font-semibold !text-brand-text"
                  : ""
              }
            >
              Bắt đầu từ trang này
            </Button>
            <Button
              type="button"
              size="sm"
              variant={viewPage === pages.pageEnd ? "outline" : "secondary"}
              disabled={disabled}
              onClick={setEndHere}
              className={
                viewPage === pages.pageEnd
                  ? "!border-brand-text !bg-brand-subtle !font-semibold !text-brand-text"
                  : ""
              }
            >
              Kết thúc ở trang này
            </Button>
          </div>
        </>
      ) : (
        <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-3">
          {canPreview(material.filename) ? (
            <PagePreview materialId={material.id} page={1} fit />
          ) : (
            <div className="w-full max-w-lg rounded-xl border border-border bg-surface p-5 text-sm shadow-card">
              <p className="font-semibold text-fg">Dùng cả file</p>
              <p className="mt-1 text-fg-secondary">{describeMaterial(material)}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
