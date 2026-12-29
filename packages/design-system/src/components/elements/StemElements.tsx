import React from "react";
import type {
  FormulaLegendElement,
  PitfallAlertElement,
  StepDerivationElement,
  TheoremBoxElement,
  TheoremKind,
} from "../../types/elements";
import type { SlideThemePreset } from "../../types/slide";
import { SlideText } from "../slide-text";
import { fitFormulaSize } from "../text-metrics.ts";
import { ELEMENT_SIZES, formulaLegendColumns, stepLabelWidth } from "./element-fit.ts";
import { splitInlineMath } from "./inline-math.ts";

export interface ElementRenderContext {
  theme: SlideThemePreset;
  bodyPx: (val: number) => number;
  bodyTextPx: (val: number) => number;
  /** Bề rộng cột nội dung ở khung chuẩn 1920px (full hoặc cột chữ của image_split). */
  contentWidth: number;
  showCitations?: boolean;
  /** Hiện đáp án đúng và lời giải của mini_quiz (mặc định true). */
  revealAnswer?: boolean;
  /** Độ mờ 0..1 của bước thứ step trong tổng total bước (mặc định 1 trên web). */
  getStepProgress?: (step: number, total: number) => number;
  renderFormulaHtml?: (latex: string, inline?: boolean) => string | null;
}

const THEOREM_KIND_LABELS: Record<TheoremKind, string> = {
  theorem: "Định lý",
  definition: "Định nghĩa",
  corollary: "Hệ quả",
  law: "Định luật",
  lemma: "Bổ đề",
};

function FormulaFallback({ latex, theme }: { latex: string; theme: SlideThemePreset }) {
  return (
    <code
      style={{
        fontFamily: theme.mono_font_family || "monospace",
        color: theme.accent_color,
      }}
    >
      {latex}
    </code>
  );
}

/** Vẽ một công thức LaTeX (display hoặc inline); không có bộ vẽ KaTeX thì hiện LaTeX thô. */
function FormulaOutput({
  path,
  latex,
  inline = false,
  theme,
  renderFormulaHtml,
}: {
  /** Vị trí trong khối, để sửa được ngay trên slide. */
  path?: string;
  latex: string;
  inline?: boolean;
  theme: SlideThemePreset;
  renderFormulaHtml?: (latex: string, inline?: boolean) => string | null;
}) {
  const html = renderFormulaHtml ? renderFormulaHtml(latex, inline) : null;
  const drawn = !html ? (
    <FormulaFallback latex={latex} theme={theme} />
  ) : inline ? (
    <span dangerouslySetInnerHTML={{ __html: html }} />
  ) : (
    <div dangerouslySetInnerHTML={{ __html: html }} />
  );
  if (!path) return drawn;
  return (
    <SlideText path={path} value={latex} kind="formula" block={!inline}>
      {drawn}
    </SlideText>
  );
}

/** Vẽ câu chữ có thể xen công thức `$...$`, dùng chung cho các khối chuyên môn (DS-04..07). */
export function InlineMathText({
  path,
  text,
  theme,
  renderFormulaHtml,
}: {
  /** Vị trí trong khối, để sửa được ngay trên slide. */
  path?: string;
  text: string;
  theme: SlideThemePreset;
  renderFormulaHtml?: (latex: string, inline?: boolean) => string | null;
}) {
  const segments = splitInlineMath(text);
  const drawn = segments.some((seg) => seg.math)
    ? segments.map((seg, idx) =>
        seg.math ? (
          <FormulaOutput
            key={idx}
            latex={seg.text}
            inline
            theme={theme}
            renderFormulaHtml={renderFormulaHtml}
          />
        ) : (
          <React.Fragment key={idx}>{seg.text}</React.Fragment>
        )
      )
    : segments.map((seg) => seg.text).join("");
  if (!path) return <>{drawn}</>;
  return (
    <SlideText path={path} value={text}>
      {drawn}
    </SlideText>
  );
}

export function TheoremBox({
  element,
  ctx,
}: {
  element: TheoremBoxElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth, renderFormulaHtml } = ctx;
  const s = ELEMENT_SIZES.theorem;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const badgeText = element.label?.trim() || THEOREM_KIND_LABELS[element.kind] || "Định lý";
  const hasHypothesis = Boolean(element.hypothesis?.trim());
  const innerWidth = contentWidth - 2 * s.padX - s.borderLeft - 2;
  const formulaInner = Math.max(120, innerWidth - 2 * s.formulaPadX);
  const formulaSize = element.formula_latex?.trim()
    ? fitFormulaSize(element.formula_latex, formulaInner, s.formulaMaxSize)
    : s.formulaMaxSize;

  return (
    <div
      data-element="theorem_box"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderLeft: `${Math.max(4, bodyPx(s.borderLeft))}px solid ${theme.primary_color}`,
        borderRadius: bodyPx(ELEMENT_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
      }}
    >
      <div>
        <span
          style={{
            display: "inline-block",
            fontSize: bodyTextPx(s.badgeFontSize),
            fontWeight: 700,
            lineHeight: 1.25,
            color: theme.primary_color,
            backgroundColor: theme.background_color,
            border: `1px solid ${border}`,
            borderRadius: bodyPx(8),
            padding: `${bodyPx(s.badgePadY)}px ${bodyPx(s.badgePadX)}px`,
          }}
        >
          <SlideText path="label" value={element.label}>
            {badgeText}
          </SlideText>
        </span>
      </div>

      <div
        style={{
          fontSize: bodyTextPx(s.titleFontSize),
          fontWeight: 700,
          lineHeight: s.titleLineHeight,
          color: theme.text_color,
        }}
      >
        <SlideText path="title" value={element.title} />
      </div>

      {hasHypothesis ? (
        <>
          <div
            style={{
              fontSize: bodyTextPx(s.textFontSize),
              lineHeight: s.textLineHeight,
              color: theme.text_color,
            }}
          >
            <span
              style={{
                fontWeight: 700,
                fontSize: bodyTextPx(s.labelFontSize),
                color: theme.accent_color,
                marginRight: bodyPx(8),
              }}
            >
              Giả thiết:
            </span>
            <InlineMathText
              path="hypothesis"
              text={element.hypothesis}
              theme={theme}
              renderFormulaHtml={renderFormulaHtml}
            />
          </div>
          <div
            style={{
              fontSize: bodyTextPx(s.textFontSize),
              lineHeight: s.textLineHeight,
              color: theme.text_color,
            }}
          >
            <span
              style={{
                fontWeight: 700,
                fontSize: bodyTextPx(s.labelFontSize),
                color: theme.primary_color,
                marginRight: bodyPx(8),
              }}
            >
              Kết luận:
            </span>
            <InlineMathText
              path="conclusion"
              text={element.conclusion}
              theme={theme}
              renderFormulaHtml={renderFormulaHtml}
            />
          </div>
        </>
      ) : (
        <div
          style={{
            fontSize: bodyTextPx(s.textFontSize),
            lineHeight: s.textLineHeight,
            color: theme.text_color,
          }}
        >
          <InlineMathText
            path="conclusion"
            text={element.conclusion}
            theme={theme}
            renderFormulaHtml={renderFormulaHtml}
          />
        </div>
      )}

      {element.formula_latex?.trim() && (
        <div
          style={{
            boxSizing: "border-box",
            width: "100%",
            backgroundColor: theme.background_color,
            border: `1px solid ${border}`,
            borderRadius: bodyPx(12),
            padding: `${bodyPx(s.formulaPadY)}px ${bodyPx(s.formulaPadX)}px`,
            fontSize: bodyTextPx(formulaSize),
            overflowX: "clip",
          }}
        >
          <FormulaOutput
            path="formula_latex"
            latex={element.formula_latex}
            theme={theme}
            renderFormulaHtml={renderFormulaHtml}
          />
        </div>
      )}
    </div>
  );
}

export function FormulaLegend({
  element,
  ctx,
}: {
  element: FormulaLegendElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth, renderFormulaHtml } = ctx;
  const s = ELEMENT_SIZES.formulaLegend;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const innerWidth = contentWidth - 2 * s.padX - 2;
  const formulaInner = Math.max(120, innerWidth - 2 * s.formulaPadX);
  const formulaSize = fitFormulaSize(element.formula_latex, formulaInner, s.formulaMaxSize);
  const cols = formulaLegendColumns(element.items.length, contentWidth);

  return (
    <div
      data-element="formula_legend"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(ELEMENT_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
      }}
    >
      <div
        style={{
          boxSizing: "border-box",
          width: "100%",
          backgroundColor: theme.background_color,
          border: `1px solid ${border}`,
          borderRadius: bodyPx(12),
          padding: `${bodyPx(s.formulaPadY)}px ${bodyPx(s.formulaPadX)}px`,
          fontSize: bodyTextPx(formulaSize),
          overflowX: "clip",
        }}
      >
        <FormulaOutput
          path="formula_latex"
            latex={element.formula_latex}
          theme={theme}
          renderFormulaHtml={renderFormulaHtml}
        />
      </div>

      {element.caption?.trim() && (
        <div
          style={{
            fontSize: bodyTextPx(s.captionFontSize),
            lineHeight: s.captionLineHeight,
            color: theme.muted_text_color,
          }}
        >
          <SlideText path="caption" value={element.caption} />
        </div>
      )}

      {element.items.length > 0 && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`,
            gap: bodyPx(s.gridGap),
          }}
        >
          {element.items.map((item, idx) => (
            <div
              key={idx}
              style={{
                boxSizing: "border-box",
                minWidth: 0,
                backgroundColor: theme.background_color,
                border: `1px solid ${border}`,
                borderRadius: bodyPx(12),
                padding: `${bodyPx(s.cardPadY)}px ${bodyPx(s.cardPadX)}px`,
                display: "flex",
                flexDirection: "column",
                gap: bodyPx(s.cardGap),
              }}
            >
              <div
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  alignItems: "baseline",
                  gap: bodyPx(8),
                }}
              >
                <span
                  style={{
                    fontSize: bodyTextPx(s.symbolFontSize),
                    fontWeight: 700,
                    color: theme.primary_color,
                  }}
                >
                  <FormulaOutput
                    path={`items.${idx}.symbol`}
                    latex={item.symbol}
                    inline
                    theme={theme}
                    renderFormulaHtml={renderFormulaHtml}
                  />
                </span>
                {item.unit?.trim() && (
                  <span
                    style={{
                      fontSize: bodyTextPx(s.unitFontSize),
                      fontFamily: theme.mono_font_family || "monospace",
                      color: theme.muted_text_color,
                    }}
                  >
                    [<SlideText path={`items.${idx}.unit`} value={item.unit} />]
                  </span>
                )}
              </div>
              <div
                style={{
                  fontSize: bodyTextPx(s.meaningFontSize),
                  lineHeight: s.meaningLineHeight,
                  color: theme.text_color,
                }}
              >
                <InlineMathText
                  path={`items.${idx}.meaning`}
                  text={item.meaning}
                  theme={theme}
                  renderFormulaHtml={renderFormulaHtml}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function StepDerivation({
  element,
  ctx,
}: {
  element: StepDerivationElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth, renderFormulaHtml } = ctx;
  const s = ELEMENT_SIZES.stepDerivation;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const innerWidth = contentWidth - 2 * s.padX - 2;

  return (
    <div
      data-element="step_derivation"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(ELEMENT_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        overflowWrap: "anywhere",
      }}
    >
      {element.title?.trim() && (
        <div
          style={{
            fontSize: bodyTextPx(s.titleFontSize),
            fontWeight: 700,
            lineHeight: s.titleLineHeight,
            color: theme.primary_color,
            marginBottom: bodyPx(s.titleMarginBottom),
          }}
        >
          <SlideText path="title" value={element.title} />
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column" }}>
        {element.steps.map((step, idx) => {
          const stepOpacity = ctx.getStepProgress
            ? ctx.getStepProgress(idx, element.steps.length)
            : 1;
          const labelText = step.label?.trim() || `Bước ${idx + 1}`;
          const labelW = stepLabelWidth(labelText, innerWidth);
          const exprInnerWidth = Math.max(
            120,
            innerWidth - 2 * s.stepPadX - 2 - labelW - s.labelGap
          );
          const fSize = step.is_latex
            ? fitFormulaSize(step.expression, exprInnerWidth, s.exprFormulaMaxSize)
            : s.exprFontSize;
          const stepFormulaHtml =
            step.is_latex && renderFormulaHtml
              ? renderFormulaHtml(`\\displaystyle ${step.expression}`, true)
              : null;

          return (
            <div
              key={idx}
              data-step={idx}
              style={{
                marginTop: idx > 0 ? bodyPx(s.stepGap) : 0,
                display: "flex",
                flexDirection: "column",
                ...(stepOpacity < 1 ? { opacity: stepOpacity } : {}),
              }}
            >
              {(step.note?.trim() || idx > 0) && (
                <div
                  style={{
                    display: "flex",
                    alignItems: "baseline",
                    gap: bodyPx(8),
                    fontSize: bodyTextPx(s.noteFontSize),
                    lineHeight: s.noteLineHeight,
                    color: theme.muted_text_color,
                    marginBottom: bodyPx(s.noteGap),
                    paddingLeft: bodyPx(8),
                  }}
                >
                  <span style={{ color: theme.accent_color, fontWeight: 700, flexShrink: 0 }}>
                    ↓
                  </span>
                  {step.note?.trim() && (
                    <span>
                      <InlineMathText
                        path={`steps.${idx}.note`}
                        text={step.note}
                        theme={theme}
                        renderFormulaHtml={renderFormulaHtml}
                      />
                    </span>
                  )}
                </div>
              )}

              <div
                style={{
                  boxSizing: "border-box",
                  width: "100%",
                  backgroundColor: theme.background_color,
                  border: `1px solid ${border}`,
                  borderRadius: bodyPx(12),
                  padding: `${bodyPx(s.stepPadY)}px ${bodyPx(s.stepPadX)}px`,
                  display: "flex",
                  alignItems: "center",
                  gap: bodyPx(s.labelGap),
                }}
              >
                <span
                  style={{
                    flexShrink: 0,
                    width: bodyPx(labelW),
                    fontSize: bodyTextPx(s.labelFontSize),
                    fontWeight: 700,
                    color: theme.primary_color,
                  }}
                >
                  <SlideText path={`steps.${idx}.label`} value={step.label}>
                    {labelText}
                  </SlideText>
                </span>

                <div
                  style={{
                    flex: 1,
                    minWidth: 0,
                    fontSize: bodyTextPx(fSize),
                    lineHeight: s.exprLineHeight,
                    color: theme.text_color,
                    overflowX: "clip",
                  }}
                >
                  {step.is_latex ? (
                    <SlideText
                      path={`steps.${idx}.expression`}
                      value={step.expression}
                      kind="formula"
                    >
                      {stepFormulaHtml ? (
                        <span dangerouslySetInnerHTML={{ __html: stepFormulaHtml }} />
                      ) : (
                        <FormulaFallback latex={step.expression} theme={theme} />
                      )}
                    </SlideText>
                  ) : (
                    <InlineMathText
                      path={`steps.${idx}.expression`}
                      text={step.expression}
                      theme={theme}
                      renderFormulaHtml={renderFormulaHtml}
                    />
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function PitfallAlert({
  element,
  ctx,
}: {
  element: PitfallAlertElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, renderFormulaHtml } = ctx;
  const s = ELEMENT_SIZES.pitfall;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const alertColor = element.severity === "danger" ? theme.danger_color : theme.warning_color;

  return (
    <div
      data-element="pitfall_alert"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderLeft: `${Math.max(4, bodyPx(s.borderLeft))}px solid ${alertColor}`,
        borderRadius: bodyPx(ELEMENT_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
      }}
    >
      <div
        style={{
          fontSize: bodyTextPx(s.titleFontSize),
          fontWeight: 700,
          lineHeight: s.titleLineHeight,
          color: alertColor,
        }}
      >
        <SlideText path="title" value={element.title} />
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: bodyPx(s.rowGap) }}>
        <div
          style={{
            boxSizing: "border-box",
            backgroundColor: theme.background_color,
            border: `1px solid ${border}`,
            borderRadius: bodyPx(12),
            padding: `${bodyPx(s.boxPadY)}px ${bodyPx(s.boxPadX)}px`,
          }}
        >
          <div
            style={{
              fontSize: bodyTextPx(s.labelFontSize),
              fontWeight: 700,
              color: alertColor,
              marginBottom: bodyPx(4),
            }}
          >
            Lỗi hay gặp
          </div>
          <div
            style={{
              fontSize: bodyTextPx(s.textFontSize),
              lineHeight: s.textLineHeight,
              color: theme.text_color,
            }}
          >
            <InlineMathText
              path="mistake"
              text={element.mistake}
              theme={theme}
              renderFormulaHtml={renderFormulaHtml}
            />
          </div>
        </div>

        <div
          style={{
            boxSizing: "border-box",
            backgroundColor: theme.background_color,
            border: `1px solid ${border}`,
            borderRadius: bodyPx(12),
            padding: `${bodyPx(s.boxPadY)}px ${bodyPx(s.boxPadX)}px`,
          }}
        >
          <div
            style={{
              fontSize: bodyTextPx(s.labelFontSize),
              fontWeight: 700,
              color: theme.primary_color,
              marginBottom: bodyPx(4),
            }}
          >
            Cách tránh
          </div>
          <div
            style={{
              fontSize: bodyTextPx(s.textFontSize),
              lineHeight: s.textLineHeight,
              color: theme.text_color,
            }}
          >
            <InlineMathText
              path="fix"
              text={element.fix}
              theme={theme}
              renderFormulaHtml={renderFormulaHtml}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
