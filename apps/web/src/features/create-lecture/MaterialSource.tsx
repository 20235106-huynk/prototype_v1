"use client";

/** Nguồn tài liệu của bài: tải file mới, hoặc dùng lại tài liệu đã tải lên. */
import React, { useId, useState } from "react";
import type { Material } from "@lecture/design-system";
import { MaterialInput } from "./MaterialInput";
import { MaterialPicker } from "./MaterialPicker";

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
  onChoose,
}: {
  label: string;
  material: Material | null;
  uploading: boolean;
  onFilesChange: (files: File[]) => void;
  onChoose: (material: Material) => void;
}) {
  const [mode, setMode] = useState<Mode>("upload");
  const name = useId();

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
        <MaterialInput onFilesChange={onFilesChange} />
      ) : (
        <MaterialPicker selectedId={material?.id} onChoose={onChoose} />
      )}

      <p role="status" className="text-sm text-fg-secondary">
        {uploading && "Đang tải file lên và đọc chữ... "}
        {material && `Đang dùng: ${material.filename} (${material.page_count} trang).`}
      </p>
    </div>
  );
}
