"use client";

/** Nguồn tài liệu của bài: tải file mới, hoặc dùng lại tài liệu đã tải lên. */
import React, { useId, useRef, useState } from "react";
import type { Material } from "@lecture/design-system";
import { Button } from "@/ui";
import { pageCountLabel } from "./describe-material";
import { MaterialInput } from "./MaterialInput";
import { MaterialPicker } from "./MaterialPicker";
import { MaterialReading } from "./MaterialReading";

type Mode = "upload" | "existing";

const MODES: { id: Mode; label: string }[] = [
  { id: "upload", label: "Tải file mới" },
  { id: "existing", label: "Chọn tài liệu đã có" },
];

export function MaterialSource({
  label,
  material,
  uploading,
  onFilesChange,
  onCancelUpload,
  onChoose,
  onMaterialUpdate,
}: {
  label: string;
  material: Material | null;
  uploading: boolean;
  onFilesChange: (files: File[]) => void;
  onCancelUpload: () => void;
  onChoose: (material: Material) => void;
  /** Tài liệu đang dùng vừa đổi trạng thái đọc. */
  onMaterialUpdate: (material: Material) => void;
}) {
  const [mode, setMode] = useState<Mode>("upload");
  const name = useId();
  const status = useRef<HTMLParagraphElement>(null);
  /** Đổi key để ô chọn file trống lại, chọn lại đúng file vừa hủy vẫn được. */
  const [cancelCount, setCancelCount] = useState(0);

  const cancelUpload = () => {
    onCancelUpload();
    setCancelCount((count) => count + 1);
    // Nút "Hủy tải" sắp biến mất, chuyển focus để người dùng bàn phím không bị mất chỗ.
    status.current?.focus();
  };

  return (
    <div className="space-y-3">
      <fieldset>
        <legend className="mb-1.5 text-sm font-medium text-fg">{label}</legend>
        <div className="flex flex-wrap gap-2">
          {MODES.map((option) => (
            <label
              key={option.id}
              className={`flex cursor-pointer items-center gap-2 rounded-xl border px-4 py-3 text-base text-fg ${
                mode === option.id ? "border-brand bg-brand-subtle" : "border-border bg-surface"
              }`}
            >
              <input
                type="radio"
                name={name}
                checked={mode === option.id}
                onChange={() => setMode(option.id)}
                // Enter trên ô chọn sẽ gửi cả form, nên chặn lại.
                onKeyDown={(e) => e.key === "Enter" && e.preventDefault()}
                className="h-5 w-5 accent-[var(--ds-brand)]"
              />
              {option.label}
            </label>
          ))}
        </div>
      </fieldset>

      {mode === "upload" ? (
        <MaterialInput key={cancelCount} onFilesChange={onFilesChange} />
      ) : (
        <MaterialPicker selected={material} onChoose={onChoose} />
      )}

      <p ref={status} tabIndex={-1} role="status" className="text-sm text-fg-secondary">
        {uploading && "Đang tải file lên và đọc chữ... "}
        {material && `Đang dùng: ${material.filename} (${pageCountLabel(material).toLowerCase()}).`}
      </p>
      {uploading && (
        <Button type="button" size="sm" variant="secondary" onClick={cancelUpload}>
          Hủy tải
        </Button>
      )}
      {material && (
        <MaterialReading key={material.id} material={material} onUpdate={onMaterialUpdate} />
      )}
    </div>
  );
}
