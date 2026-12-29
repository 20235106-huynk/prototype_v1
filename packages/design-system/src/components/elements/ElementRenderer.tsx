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
  DialogueBubbles,
  ErrorCorrectionPair,
  GrammarPattern,
  VocabCard,
} from "./LanguageElements";
import {
  KeyTakeaways,
  MiniQuiz,
  ObjectiveList,
} from "./GeneralElements";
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
    case "vocab_card":
      return <VocabCard element={element} ctx={ctx} />;
    case "grammar_pattern":
      return <GrammarPattern element={element} ctx={ctx} />;
    case "dialogue_bubbles":
      return <DialogueBubbles element={element} ctx={ctx} />;
    case "error_correction_pair":
      return <ErrorCorrectionPair element={element} ctx={ctx} />;
    case "objective_list":
      return <ObjectiveList element={element} ctx={ctx} />;
    case "key_takeaways":
      return <KeyTakeaways element={element} ctx={ctx} />;
    case "mini_quiz":
      return <MiniQuiz element={element} ctx={ctx} />;
    default:
      return null;
  }
}
