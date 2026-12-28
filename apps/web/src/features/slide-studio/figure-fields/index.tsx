"use client";

/** Chọn bộ ô nhập theo loại hình và liệt kê các đường dẫn ô đang hiển thị. */
import React from "react";
import { SOLID_VERTEX_NAMES, type FigureForm } from "../figure-form";
import { MoleculeFields, PeriodicTableFields } from "./ChemistryFields";
import { CircuitFields } from "./CircuitFields";
import { ForceFields } from "./ForceFields";
import { Geometry2DFields } from "./Geometry2DFields";
import { GraphFields } from "./GraphFields";
import { LensFields } from "./LensFields";
import { ChartFields, SolidFields } from "./SolidAndChartFields";

export function knownFieldPaths(form: FigureForm): Set<string> {
  const paths = new Set<string>();
  switch (form.kind) {
    case "function_graph":
      paths.add("expression");
      paths.add("x_min");
      paths.add("x_max");
      break;
    case "variation_table":
      paths.add("expression");
      break;
    case "geometry_2d":
      paths.add("points");
      paths.add("constructions");
      form.points.forEach((_, i) => {
        paths.add(`points.${i}.name`);
        paths.add(`points.${i}.x`);
        paths.add(`points.${i}.y`);
      });
      break;
    case "solid_geometry": {
      paths.add("solid");
      paths.add("vertex_names");
      const count =
        form.vertex_names.length > 0
          ? form.vertex_names.length
          : SOLID_VERTEX_NAMES[form.solid].length;
      for (let i = 0; i < count; i += 1) {
        paths.add(`vertex_names.${i}`);
      }
      break;
    }
    case "data_chart":
      paths.add("chart_type");
      paths.add("rows");
      form.rows.forEach((_, i) => {
        paths.add(`rows.${i}.label`);
        paths.add(`rows.${i}.value`);
      });
      if (form.chart_type !== "pie") {
        paths.add("x_label");
        paths.add("y_label");
      }
      break;
    case "force_diagram":
      paths.add("scene");
      paths.add("mass_kg");
      if (form.scene === "inclined_plane") paths.add("angle_degrees");
      if (form.scene !== "hanging_rope") {
        paths.add("friction");
        if (form.friction) {
          paths.add("friction.static");
          paths.add("friction.kinetic");
        }
      }
      break;
    case "lens_ray":
      paths.add("lens");
      paths.add("focal_length");
      paths.add("object_distance");
      paths.add("object_height");
      break;
    case "circuit":
      paths.add("loop");
      form.loop.forEach((item, idx) => {
        if ("branches" in item) {
          item.branches.forEach((branch, bIdx) => {
            branch.forEach((_, cIdx) => {
              paths.add(`loop.${idx}.branches.${bIdx}.${cIdx}.type`);
              paths.add(`loop.${idx}.branches.${bIdx}.${cIdx}.label`);
            });
          });
        } else {
          paths.add(`loop.${idx}.type`);
          paths.add(`loop.${idx}.label`);
        }
      });
      break;
    case "molecule":
      paths.add("name");
      break;
    case "periodic_table":
      paths.add("highlighted");
      break;
  }
  return paths;
}

export function FigureFields({
  form,
  errors,
  onChange,
}: {
  form: FigureForm;
  errors: Record<string, string>;
  onChange: (next: FigureForm) => void;
}) {
  switch (form.kind) {
    case "function_graph":
    case "variation_table":
      return <GraphFields form={form} errors={errors} onChange={onChange} />;
    case "geometry_2d":
      return <Geometry2DFields form={form} errors={errors} onChange={onChange} />;
    case "solid_geometry":
      return <SolidFields form={form} errors={errors} onChange={onChange} />;
    case "data_chart":
      return <ChartFields form={form} errors={errors} onChange={onChange} />;
    case "force_diagram":
      return <ForceFields form={form} errors={errors} onChange={onChange} />;
    case "lens_ray":
      return <LensFields form={form} errors={errors} onChange={onChange} />;
    case "circuit":
      return <CircuitFields form={form} errors={errors} onChange={onChange} />;
    case "molecule":
      return <MoleculeFields form={form} errors={errors} onChange={onChange} />;
    case "periodic_table":
      return <PeriodicTableFields form={form} errors={errors} onChange={onChange} />;
  }
}
