"use client";

/** Ô nhập cho sơ đồ tia sáng qua thấu kính. */
import React from "react";
import type { LensRayFigure } from "@lecture/design-system";
import type { LensRayForm } from "../figure-form";
import { SelectField, TextField } from "./FieldControl";

const LENS_OPTIONS: { value: LensRayFigure["lens"]; label: string }[] = [
  { value: "converging", label: "Thấu kính hội tụ" },
  { value: "diverging", label: "Thấu kính phân kỳ" },
];

export function LensFields({
  form,
  errors,
  onChange,
}: {
  form: LensRayForm;
  errors: Record<string, string>;
  onChange: (next: LensRayForm) => void;
}) {
  return (
    <div className="space-y-2.5">
      <SelectField
        label="Loại thấu kính"
        value={form.lens}
        options={LENS_OPTIONS}
        error={errors.lens}
        onChange={(lens) => onChange({ ...form, lens })}
      />
      <div className="grid grid-cols-3 gap-2">
        <TextField
          label="Tiêu cự"
          decimal
          value={form.focal_length}
          error={errors.focal_length}
          onChange={(focal_length) => onChange({ ...form, focal_length })}
        />
        <TextField
          label="Khoảng cách vật"
          decimal
          value={form.object_distance}
          error={errors.object_distance}
          onChange={(object_distance) => onChange({ ...form, object_distance })}
        />
        <TextField
          label="Chiều cao vật"
          decimal
          value={form.object_height}
          error={errors.object_height}
          onChange={(object_height) => onChange({ ...form, object_height })}
        />
      </div>
      <p className="text-xs text-fg-muted">Ba độ dài cùng đơn vị.</p>
    </div>
  );
}
