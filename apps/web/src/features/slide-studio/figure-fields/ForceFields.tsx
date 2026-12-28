"use client";

/** Ô nhập cho sơ đồ lực. */
import React from "react";
import type { ForceDiagramFigure } from "@lecture/design-system";
import { CheckboxField } from "@/ui";
import { changeScene, type ForceDiagramForm } from "../figure-form";
import { SelectField, TextField } from "./FieldControl";

const SCENE_OPTIONS: { value: ForceDiagramFigure["scene"]; label: string }[] = [
  { value: "flat_surface", label: "Mặt phẳng ngang" },
  { value: "inclined_plane", label: "Mặt nghiêng" },
  { value: "hanging_rope", label: "Vật treo trên dây" },
];

export function ForceFields({
  form,
  errors,
  onChange,
}: {
  form: ForceDiagramForm;
  errors: Record<string, string>;
  onChange: (next: ForceDiagramForm) => void;
}) {
  return (
    <div className="space-y-2.5">
      <SelectField
        label="Tình huống"
        value={form.scene}
        options={SCENE_OPTIONS}
        error={errors.scene}
        onChange={(scene) => onChange(changeScene(form, scene))}
      />
      <div className="grid grid-cols-2 gap-2">
        {form.scene === "inclined_plane" && (
          <TextField
            label="Góc nghiêng (°)"
            decimal
            value={form.angle_degrees}
            error={errors.angle_degrees}
            onChange={(angle_degrees) => onChange({ ...form, angle_degrees })}
          />
        )}
        <TextField
          label="Khối lượng (kg)"
          decimal
          value={form.mass_kg}
          error={errors.mass_kg}
          onChange={(mass_kg) => onChange({ ...form, mass_kg })}
        />
      </div>
      {form.scene !== "hanging_rope" && (
        <div className="space-y-2">
          <CheckboxField
            checked={form.friction !== null}
            onChange={(checked) =>
              onChange({
                ...form,
                friction: checked ? { static: "0,3", kinetic: "0,2" } : null,
              })
            }
            label="Có ma sát"
          />
          {form.friction && (
            <div className="grid grid-cols-2 gap-2">
              <TextField
                label="Hệ số ma sát nghỉ"
                decimal
                value={form.friction.static}
                error={errors["friction.static"]}
                onChange={(value) =>
                  onChange({
                    ...form,
                    friction: { ...form.friction!, static: value },
                  })
                }
              />
              <TextField
                label="Hệ số ma sát trượt"
                decimal
                value={form.friction.kinetic}
                error={errors["friction.kinetic"]}
                onChange={(value) =>
                  onChange({
                    ...form,
                    friction: { ...form.friction!, kinetic: value },
                  })
                }
              />
            </div>
          )}
          {errors.friction && <p className="text-xs text-danger">{errors.friction}</p>}
        </div>
      )}
    </div>
  );
}
