"use client";

/** Ô nhập cho hình học phẳng: 3 hoặc 4 đỉnh và các đường dựng thêm. */
import React from "react";
import { Button, CheckboxField } from "@/ui";
import {
  addPoint,
  removePoint,
  renamePoint,
  toggleConstruction,
  type Geometry2DForm,
} from "../figure-form";
import { TextField } from "./FieldControl";

export function Geometry2DFields({
  form,
  errors,
  onChange,
}: {
  form: Geometry2DForm;
  errors: Record<string, string>;
  onChange: (next: Geometry2DForm) => void;
}) {
  const isTriangle = form.points.length === 3;
  const hasConstruction = (
    type: "altitude" | "median" | "incircle" | "circumcircle",
    vertex: number | null
  ) => form.constructions.some((c) => c.type === type && c.vertex === vertex);

  return (
    <div className="space-y-3">
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-fg-secondary">Các đỉnh</span>
          {form.points.length < 4 && (
            <Button type="button" variant="ghost" size="sm" onClick={() => onChange(addPoint(form))}>
              Thêm đỉnh thứ 4
            </Button>
          )}
        </div>
        {form.points.map((point, idx) => (
          <div key={idx} className="grid grid-cols-[4.5rem_1fr_1fr_auto] items-start gap-2">
            <TextField
              label="Tên"
              value={point.name}
              error={errors[`points.${idx}.name`]}
              onChange={(name) => onChange(renamePoint(form, idx, name))}
            />
            <TextField
              label="x"
              decimal
              value={point.x}
              error={errors[`points.${idx}.x`]}
              onChange={(x) =>
                onChange({
                  ...form,
                  points: form.points.map((p, i) => (i === idx ? { ...p, x } : p)),
                })
              }
            />
            <TextField
              label="y"
              decimal
              value={point.y}
              error={errors[`points.${idx}.y`]}
              onChange={(y) =>
                onChange({
                  ...form,
                  points: form.points.map((p, i) => (i === idx ? { ...p, y } : p)),
                })
              }
            />
            {form.points.length > 3 ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="mt-5"
                onClick={() => onChange(removePoint(form, idx))}
              >
                Bỏ
              </Button>
            ) : (
              <span />
            )}
          </div>
        ))}
        {errors.points && <p className="text-xs text-danger">{errors.points}</p>}
      </div>

      <div className="space-y-2">
        <span className="block text-xs font-medium text-fg-secondary">Đường dựng thêm</span>
        {isTriangle && (
          <div className="grid gap-1.5 sm:grid-cols-2">
            {form.points.map((p, idx) => {
              const label = p.name.trim() || `#${idx + 1}`;
              return (
                <React.Fragment key={idx}>
                  <CheckboxField
                    checked={hasConstruction("altitude", idx)}
                    onChange={() => onChange(toggleConstruction(form, "altitude", idx))}
                    label={`Đường cao từ ${label}`}
                  />
                  <CheckboxField
                    checked={hasConstruction("median", idx)}
                    onChange={() => onChange(toggleConstruction(form, "median", idx))}
                    label={`Trung tuyến từ ${label}`}
                  />
                </React.Fragment>
              );
            })}
          </div>
        )}
        <div className="flex flex-wrap gap-4">
          <CheckboxField
            checked={hasConstruction("incircle", null)}
            onChange={() => onChange(toggleConstruction(form, "incircle", null))}
            label="Đường tròn nội tiếp"
          />
          <CheckboxField
            checked={hasConstruction("circumcircle", null)}
            onChange={() => onChange(toggleConstruction(form, "circumcircle", null))}
            label="Đường tròn ngoại tiếp"
          />
        </div>
        {errors.constructions && <p className="text-xs text-danger">{errors.constructions}</p>}
      </div>
    </div>
  );
}
