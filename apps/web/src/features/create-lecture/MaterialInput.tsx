"use client";

/** Ô chọn file tài liệu: một file, hoặc nhiều ảnh chụp trang sách. */
import React, { useState } from "react";
import type { Material } from "@lecture/design-system";
import { Alert, FieldLabel, Input } from "@/ui";

function isImageFile(file: File): boolean {
  return file.type.startsWith("image/") || /\.(png|jpe?g|webp)$/i.test(file.name);
}

export function MaterialInput({
  label,
  material,
  onFilesChange,
}: {
  label: string;
  material: Material | null;
  onFilesChange: (files: File[]) => void;
}) {
  const [hint, setHint] = useState("");

  function handleFiles(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    const files = Array.from(fileList);
    if (files.length > 1 && !files.every(isImageFile)) {
      setHint("Khi chọn nhiều file cùng lúc, bạn chỉ chọn ảnh chụp trang sách (.png, .jpg, .webp).");
      return;
    }
    setHint("");
    onFilesChange(files);
  }

  return (
    <div>
      <FieldLabel htmlFor="material-file" hint="PDF, Word, PowerPoint, nhiều ảnh trang sách, văn bản">
        {label}
      </FieldLabel>
      <Input
        id="material-file"
        type="file"
        multiple
        accept=".pdf,.docx,.pptx,.png,.jpg,.jpeg,.webp,.md,.txt"
        onChange={(e) => handleFiles(e.target.files)}
      />
      {hint && (
        <Alert variant="warning" className="mt-2">
          {hint}
        </Alert>
      )}
      {material && (
        <p className="mt-1 text-sm text-fg-secondary">
          Đang dùng: {material.filename} ({material.page_count} trang).
        </p>
      )}
    </div>
  );
}
