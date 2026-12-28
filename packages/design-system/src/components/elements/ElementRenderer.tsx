import React from "react";
import type { SlideElement } from "../../types/elements";
import {
  FormulaLegend,
  PitfallAlert,
  StepDerivation,
  TheoremBox,
  type ElementRenderContext,
} from "./StemElements";

export interface ElementRendererProps extends ElementRenderContext {
  element: SlideElement;
}

/** Điều phối vẽ khối chuyên môn theo `element.type`; loại chưa hỗ trợ trả null. */
export function ElementRenderer({ element, ...ctx }: ElementRendererProps) {
  switch (element.type) {
    case "theorem_box":
      return <TheoremBox element={element} ctx={ctx} />;
    case "formula_legend":
      return <FormulaLegend element={element} ctx={ctx} />;
    case "step_derivation":
      return <StepDerivation element={element} ctx={ctx} />;
    case "pitfall_alert":
      return <PitfallAlert element={element} ctx={ctx} />;
    default:
      return null;
  }
}
