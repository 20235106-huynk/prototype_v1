"use client";

/** Ô nhập cho đồ thị hàm số và bảng biến thiên. */
import React from "react";
import type { FunctionGraphForm, VariationTableForm } from "../figure-form";
import { TextField } from "./FieldControl";

export function GraphFields({
  form,
  errors,
  onChange,
}: {
  form: FunctionGraphForm | VariationTableForm;
  errors: Record<string, string>;
  onChange: (next: FunctionGraphForm | VariationTableForm) => void;
}) {
  return (
    <div className="space-y-2.5">
      <TextField
        label="Hàm số"
        hint="Ví dụ: x^3 - 3*x + 1"
        placeholder="x^3 - 3*x + 1"
        value={form.expression}
        error={errors.expression}
        onChange={(expression) => onChange({ ...form, expression })}
      />
      {form.kind === "function_graph" && (
        <div className="grid grid-cols-2 gap-2">
          <TextField
            label="x nhỏ nhất"
            decimal
            value={form.x_min}
            error={errors.x_min}
            onChange={(x_min) => onChange({ ...form, x_min })}
          />
          <TextField
            label="x lớn nhất"
            decimal
            value={form.x_max}
            error={errors.x_max}
            onChange={(x_max) => onChange({ ...form, x_max })}
          />
        </div>
      )}
    </div>
  );
}
