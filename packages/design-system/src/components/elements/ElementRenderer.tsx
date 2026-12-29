import React from "react";
import type { SlideElement } from "../../types/elements";
import {
  CodeSpotlight,
  ComplexityChips,
  FlowDiagram,
  IoTrace,
} from "./CsElements";
import {
  CauseEffectMatrix,
  SourceQuote,
  StatCards,
  TimelineStrip,
} from "./HumanitiesElements";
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
    case "code_spotlight":
      return <CodeSpotlight element={element} ctx={ctx} />;
    case "io_trace":
      return <IoTrace element={element} ctx={ctx} />;
    case "flow_diagram":
      return <FlowDiagram element={element} ctx={ctx} />;
    case "complexity_chips":
      return <ComplexityChips element={element} ctx={ctx} />;
    case "stat_cards":
      return <StatCards element={element} ctx={ctx} />;
    case "timeline_strip":
      return <TimelineStrip element={element} ctx={ctx} />;
    case "cause_effect_matrix":
      return <CauseEffectMatrix element={element} ctx={ctx} />;
    case "source_quote":
      return <SourceQuote element={element} ctx={ctx} />;
    default:
      return null;
  }
}
