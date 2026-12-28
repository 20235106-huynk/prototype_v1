"use client";

/** Ô nhập cho công thức cấu tạo và bảng tuần hoàn. */
import React from "react";
import type { MoleculeForm, PeriodicTableForm } from "../figure-form";
import { TextField } from "./FieldControl";

export function MoleculeFields({
  form,
  errors,
  onChange,
}: {
  form: MoleculeForm;
  errors: Record<string, string>;
  onChange: (next: MoleculeForm) => void;
}) {
  return (
    <TextField
      label="Tên chất"
      hint="Ví dụ: metan, benzen, etanol"
      placeholder="benzen"
      value={form.name}
      error={errors.name}
      onChange={(name) => onChange({ ...form, name })}
    />
  );
}

export function PeriodicTableFields({
  form,
  errors,
  onChange,
}: {
  form: PeriodicTableForm;
  errors: Record<string, string>;
  onChange: (next: PeriodicTableForm) => void;
}) {
  return (
    <TextField
      label="Ký hiệu các nguyên tố cần tô nổi"
      hint="Cách nhau bằng dấu phẩy hoặc dấu cách"
      placeholder="Na, Cl"
      value={form.highlighted}
      error={errors.highlighted}
      onChange={(highlighted) => onChange({ ...form, highlighted })}
    />
  );
}
