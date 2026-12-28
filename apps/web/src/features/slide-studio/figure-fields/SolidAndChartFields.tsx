"use client";

/** Ô nhập cho hình không gian và biểu đồ số liệu. */
import React from "react";
import type { DataChartFigure, SolidGeometryFigure } from "@lecture/design-system";
import { Button } from "@/ui";
import {
  changeSolid,
  SOLID_VERTEX_NAMES,
  type DataChartForm,
  type SolidGeometryForm,
} from "../figure-form";
import { SelectField, TextField } from "./FieldControl";

const SOLID_OPTIONS: { value: SolidGeometryFigure["solid"]; label: string }[] = [
  { value: "triangular_pyramid", label: "Chóp tam giác" },
  { value: "square_pyramid", label: "Chóp tứ giác" },
  { value: "triangular_prism", label: "Lăng trụ tam giác" },
  { value: "box", label: "Hình hộp" },
  { value: "cone", label: "Hình nón" },
  { value: "cylinder", label: "Hình trụ" },
  { value: "sphere", label: "Hình cầu" },
];

const CHART_OPTIONS: { value: DataChartFigure["chart_type"]; label: string }[] = [
  { value: "bar", label: "Biểu đồ cột" },
  { value: "line", label: "Biểu đồ đường" },
  { value: "pie", label: "Biểu đồ quạt" },
];

export function SolidFields({
  form,
  errors,
  onChange,
}: {
  form: SolidGeometryForm;
  errors: Record<string, string>;
  onChange: (next: SolidGeometryForm) => void;
}) {
  const names =
    form.vertex_names.length > 0 ? form.vertex_names : SOLID_VERTEX_NAMES[form.solid];

  return (
    <div className="space-y-2.5">
      <SelectField
        label="Loại khối"
        value={form.solid}
        options={SOLID_OPTIONS}
        error={errors.solid}
        onChange={(solid) => onChange(changeSolid(form, solid))}
      />
      <div className="grid grid-cols-4 gap-2">
        {names.map((name, idx) => (
          <TextField
            key={idx}
            label={`Điểm ${idx + 1}`}
            value={name}
            error={errors[`vertex_names.${idx}`]}
            onChange={(value) => {
              const next = [...names];
              next[idx] = value;
              onChange({ ...form, vertex_names: next });
            }}
          />
        ))}
      </div>
      {errors.vertex_names && <p className="text-xs text-danger">{errors.vertex_names}</p>}
    </div>
  );
}

export function ChartFields({
  form,
  errors,
  onChange,
}: {
  form: DataChartForm;
  errors: Record<string, string>;
  onChange: (next: DataChartForm) => void;
}) {
  return (
    <div className="space-y-2.5">
      <SelectField
        label="Loại biểu đồ"
        value={form.chart_type}
        options={CHART_OPTIONS}
        error={errors.chart_type}
        onChange={(chart_type) => onChange({ ...form, chart_type })}
      />
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-fg-secondary">Số liệu</span>
          {form.rows.length < 12 && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() =>
                onChange({ ...form, rows: [...form.rows, { label: "", value: "0" }] })
              }
            >
              Thêm dòng
            </Button>
          )}
        </div>
        {form.rows.map((row, idx) => (
          <div key={idx} className="grid grid-cols-[1fr_7rem_auto] items-start gap-2">
            <TextField
              label={`Nhãn ${idx + 1}`}
              value={row.label}
              error={errors[`rows.${idx}.label`]}
              onChange={(label) =>
                onChange({
                  ...form,
                  rows: form.rows.map((r, i) => (i === idx ? { ...r, label } : r)),
                })
              }
            />
            <TextField
              label="Giá trị"
              decimal
              value={row.value}
              error={errors[`rows.${idx}.value`]}
              onChange={(value) =>
                onChange({
                  ...form,
                  rows: form.rows.map((r, i) => (i === idx ? { ...r, value } : r)),
                })
              }
            />
            {form.rows.length > 1 ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="mt-5"
                onClick={() =>
                  onChange({ ...form, rows: form.rows.filter((_, i) => i !== idx) })
                }
              >
                Bỏ
              </Button>
            ) : (
              <span />
            )}
          </div>
        ))}
        {errors.rows && <p className="text-xs text-danger">{errors.rows}</p>}
      </div>
      {form.chart_type !== "pie" && (
        <div className="grid grid-cols-2 gap-2">
          <TextField
            label="Tên trục ngang"
            value={form.x_label}
            error={errors.x_label}
            onChange={(x_label) => onChange({ ...form, x_label })}
          />
          <TextField
            label="Tên trục dọc"
            value={form.y_label}
            error={errors.y_label}
            onChange={(y_label) => onChange({ ...form, y_label })}
          />
        </div>
      )}
    </div>
  );
}
