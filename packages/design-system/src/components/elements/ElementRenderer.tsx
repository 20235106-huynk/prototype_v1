import React from "react";
import { blockModule, type PackElement } from "../../ports/blocks";
import { isPackElement, type SlideElement } from "../../types/elements";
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
import { ELEMENT_SIZES } from "./element-fit";
import { packAccepts, packElementLines } from "./pack-block";

export interface ElementRendererProps extends ElementRenderContext {
  element: SlideElement;
}

interface PackBlockBoundaryProps {
  resetKey: PackElement;
  fallback: React.ReactNode;
  children: React.ReactNode;
}

interface PackBlockBoundaryState {
  failed: boolean;
  resetKey: PackElement;
}

/** Chặn lỗi vẽ của khối gói môn để không làm trắng slide (chạy được trong cả web và Remotion). */
class PackBlockBoundary extends React.Component<
  PackBlockBoundaryProps,
  PackBlockBoundaryState
> {
  constructor(props: PackBlockBoundaryProps) {
    super(props);
    this.state = { failed: false, resetKey: props.resetKey };
  }

  static getDerivedStateFromError(): Partial<PackBlockBoundaryState> {
    return { failed: true };
  }

  static getDerivedStateFromProps(
    props: PackBlockBoundaryProps,
    state: PackBlockBoundaryState
  ): Partial<PackBlockBoundaryState> | null {
    if (props.resetKey !== state.resetKey) {
      return { failed: false, resetKey: props.resetKey };
    }
    return null;
  }

  render() {
    if (this.state.failed) {
      return this.props.fallback;
    }
    return this.props.children;
  }
}

/** Thẻ chữ dự phòng khi khối gói môn chưa cài, sai dạng hoặc lỗi lúc vẽ. */
function PackFallbackCard({
  element,
  ctx,
  label,
}: {
  element: PackElement;
  ctx: ElementRenderContext;
  label?: string;
}) {
  const { theme, bodyPx, bodyTextPx } = ctx;
  const s = ELEMENT_SIZES.packFallback;
  const lines = packElementLines(element);

  return (
    <div
      style={{
        backgroundColor: theme.surface_color,
        border: `1px solid ${theme.border_color ?? `${theme.muted_text_color}33`}`,
        borderLeft: `${bodyPx(s.borderLeft)}px solid ${theme.accent_color}`,
        borderRadius: bodyPx(ELEMENT_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        color: theme.text_color,
        fontFamily: theme.font_family,
      }}
    >
      <div
        style={{
          fontSize: bodyTextPx(s.headerFontSize),
          lineHeight: s.headerLineHeight,
          fontWeight: 600,
          color: theme.accent_color,
          marginBottom: lines.length > 0 ? bodyPx(s.headerGap) : 0,
        }}
      >
        {label ?? element.type}
      </div>
      {lines.length > 0 && (
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: bodyPx(s.lineGap),
            fontSize: bodyTextPx(s.textFontSize),
            lineHeight: s.textLineHeight,
          }}
        >
          {lines.map((line, idx) => (
            <div key={idx}>{line}</div>
          ))}
        </div>
      )}
    </div>
  );
}

function PackBlockRenderer({
  element,
  ctx,
}: {
  element: PackElement;
  ctx: ElementRenderContext;
}) {
  const mod = blockModule(element.type);
  const fallback = <PackFallbackCard element={element} ctx={ctx} label={mod?.label} />;
  if (!mod || !packAccepts(mod, element)) {
    return fallback;
  }
  const Canvas = mod.Canvas;
  return (
    <PackBlockBoundary resetKey={element} fallback={fallback}>
      <Canvas element={element} ctx={ctx} />
    </PackBlockBoundary>
  );
}

/** Điều phối vẽ khối chuyên môn theo `element.type`; khối của gói môn đi qua cổng `blocks.ts`. */
export function ElementRenderer({ element, ...ctx }: ElementRendererProps) {
  if (isPackElement(element)) {
    return <PackBlockRenderer element={element} ctx={ctx} />;
  }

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
