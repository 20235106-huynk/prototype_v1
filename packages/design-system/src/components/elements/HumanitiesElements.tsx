import React from "react";
import type {
  CauseEffectMatrixElement,
  SourceQuoteElement,
  StatCardsElement,
  TimelineStripElement,
} from "../../types/elements";
import { SlideText } from "../slide-text";
import type { ElementRenderContext } from "./StemElements";
import { HorizontalArrow } from "./arrows";
import { NARROW_COLUMN_WIDTH } from "./cs-fit.ts";
import {
  HUMANITIES_SIZES,
  statValueFontSize,
  timelineDirection,
} from "./humanities-fit.ts";

export function StatCards({
  element,
  ctx,
}: {
  element: StatCardsElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth } = ctx;
  const showCitations = ctx.showCitations ?? true;
  const s = HUMANITIES_SIZES.statCards;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const isVertical = contentWidth < NARROW_COLUMN_WIDTH;

  return (
    <div
      data-element="stat_cards"
      style={{
        boxSizing: "border-box",
        width: "100%",
        display: "grid",
        gridTemplateColumns: isVertical
          ? "minmax(0, 1fr)"
          : `repeat(${Math.max(1, element.items.length)}, minmax(0, 1fr))`,
        gap: bodyPx(s.cardGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      {element.items.map((item, idx) => {
        const valueSize = statValueFontSize(item.value);
        return (
          <div
            key={idx}
            data-stat={idx}
            style={{
              boxSizing: "border-box",
              minWidth: 0,
              backgroundColor: theme.surface_color,
              border: `1px solid ${border}`,
              borderTop: `${Math.max(4, bodyPx(s.accentBorder))}px solid ${theme.primary_color}`,
              borderRadius: bodyPx(HUMANITIES_SIZES.radius),
              padding: `${bodyPx(s.cardPadY)}px ${bodyPx(s.cardPadX)}px`,
              display: "flex",
              flexDirection: "column",
              gap: bodyPx(s.innerGap),
            }}
          >
            <div
              style={{
                fontSize: bodyTextPx(valueSize),
                fontWeight: 800,
                lineHeight: s.valueLineHeight,
                color: theme.primary_color,
                overflowWrap: "anywhere",
              }}
            >
              <SlideText path={`items.${idx}.value`} value={item.value} />
            </div>
            <div
              style={{
                fontSize: bodyTextPx(s.labelFontSize),
                fontWeight: 700,
                lineHeight: s.labelLineHeight,
                color: theme.text_color,
                overflowWrap: "anywhere",
              }}
            >
              <SlideText path={`items.${idx}.label`} value={item.label} />
            </div>
            {item.detail?.trim() && (
              <div
                style={{
                  fontSize: bodyTextPx(s.detailFontSize),
                  lineHeight: s.detailLineHeight,
                  color: theme.muted_text_color,
                  overflowWrap: "anywhere",
                }}
              >
                <SlideText path={`items.${idx}.detail`} value={item.detail} />
              </div>
            )}
            {showCitations && item.source?.trim() && (
              <div
                style={{
                  marginTop: "auto",
                  paddingTop: bodyPx(s.sourcePadTop),
                  borderTop: `1px solid ${border}`,
                  fontSize: bodyTextPx(s.sourceFontSize),
                  lineHeight: s.sourceLineHeight,
                  color: theme.muted_text_color,
                  overflowWrap: "anywhere",
                }}
              >
                Nguồn: <SlideText path={`items.${idx}.source`} value={item.source} />
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

export function TimelineStrip({
  element,
  ctx,
}: {
  element: TimelineStripElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth, getStepProgress } = ctx;
  const s = HUMANITIES_SIZES.timeline;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const count = element.milestones.length;
  const direction = timelineDirection(count, contentWidth);
  const dotSize = Math.max(10, bodyPx(s.dotSize));
  const lineThickness = Math.max(2, bodyPx(s.lineThickness));
  const stepOpacity = (step: number) => (getStepProgress ? getStepProgress(step, count) : 1);

  return (
    <div
      data-element="timeline_strip"
      data-direction={direction}
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(HUMANITIES_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      {element.title?.trim() && (
        <div
          style={{
            fontSize: bodyTextPx(s.titleFontSize),
            fontWeight: 700,
            lineHeight: s.titleLineHeight,
            color: theme.primary_color,
          }}
        >
          <SlideText path="title" value={element.title} />
        </div>
      )}

      {direction === "horizontal" ? (
        <div
          style={{
            position: "relative",
            display: "grid",
            gridTemplateColumns: `repeat(${Math.max(1, count)}, minmax(0, 1fr))`,
            gap: bodyPx(s.colGap),
            alignItems: "start",
          }}
        >
          {/* Đường nối ngang chia theo từng đoạn nối mốc i-1 tới mốc i */}
          {count > 1 && (
            <div
              aria-hidden="true"
              style={{
                position: "absolute",
                top: Math.round((dotSize - lineThickness) / 2),
                left: `${50 / count}%`,
                right: `${50 / count}%`,
                height: lineThickness,
                display: "flex",
                zIndex: 0,
              }}
            >
              {Array.from({ length: count - 1 }, (_, segIdx) => {
                const connectorStep = segIdx + 1;
                const connOpacity = stepOpacity(connectorStep);
                return (
                  <div
                    key={connectorStep}
                    data-connector={connectorStep}
                    style={{
                      flex: 1,
                      height: "100%",
                      backgroundColor: theme.accent_color,
                      ...(connOpacity < 1 ? { opacity: connOpacity } : {}),
                    }}
                  />
                );
              })}
            </div>
          )}

          {element.milestones.map((m, idx) => {
            const milestoneOpacity = stepOpacity(idx);
            return (
              <div
                key={idx}
                data-milestone={idx}
                style={{
                  position: "relative",
                  zIndex: 1,
                  minWidth: 0,
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  textAlign: "center",
                  gap: bodyPx(s.textGap),
                  ...(milestoneOpacity < 1 ? { opacity: milestoneOpacity } : {}),
                }}
              >
                <div
                  aria-hidden="true"
                  style={{
                    width: dotSize,
                    height: dotSize,
                    borderRadius: "50%",
                    backgroundColor: theme.primary_color,
                    border: `${Math.max(2, bodyPx(3))}px solid ${theme.surface_color}`,
                    boxShadow: `0 0 0 ${Math.max(2, bodyPx(2))}px ${theme.accent_color}`,
                    boxSizing: "border-box",
                    marginBottom: bodyPx(s.dotGap - s.textGap),
                    flexShrink: 0,
                  }}
                />
                <div
                  style={{
                    fontSize: bodyTextPx(s.periodFontSize),
                    fontWeight: 700,
                    lineHeight: s.periodLineHeight,
                    color: theme.primary_color,
                    overflowWrap: "anywhere",
                  }}
                >
                  <SlideText path={`milestones.${idx}.period`} value={m.period} />
                </div>
                <div
                  style={{
                    fontSize: bodyTextPx(s.itemTitleFontSize),
                    fontWeight: 700,
                    lineHeight: s.itemTitleLineHeight,
                    color: theme.text_color,
                    overflowWrap: "anywhere",
                  }}
                >
                  <SlideText path={`milestones.${idx}.title`} value={m.title} />
                </div>
                {m.description?.trim() && (
                  <div
                    style={{
                      fontSize: bodyTextPx(s.descFontSize),
                      lineHeight: s.descLineHeight,
                      color: theme.muted_text_color,
                      overflowWrap: "anywhere",
                    }}
                  >
                    <SlideText path={`milestones.${idx}.description`} value={m.description} />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: bodyPx(s.rowGap) }}>
          {element.milestones.map((m, idx) => {
            const milestoneOpacity = stepOpacity(idx);
            const hasNext = idx < count - 1;
            const nextConnOpacity = hasNext ? stepOpacity(idx + 1) : 1;
            return (
              <div
                key={idx}
                data-milestone={idx}
                style={{
                  display: "flex",
                  alignItems: "stretch",
                  gap: bodyPx(s.railGap),
                  minWidth: 0,
                  ...(milestoneOpacity < 1 ? { opacity: milestoneOpacity } : {}),
                }}
              >
                {/* Đường trục dọc và chấm tròn ở bên trái */}
                <div
                  aria-hidden="true"
                  style={{
                    width: bodyPx(s.railWidth),
                    flexShrink: 0,
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                  }}
                >
                  <div
                    style={{
                      width: lineThickness,
                      height: bodyPx(6),
                      backgroundColor: idx === 0 ? "transparent" : theme.accent_color,
                      flexShrink: 0,
                    }}
                  />
                  <div
                    style={{
                      width: dotSize,
                      height: dotSize,
                      borderRadius: "50%",
                      backgroundColor: theme.primary_color,
                      border: `${Math.max(2, bodyPx(3))}px solid ${theme.surface_color}`,
                      boxShadow: `0 0 0 ${Math.max(2, bodyPx(2))}px ${theme.accent_color}`,
                      boxSizing: "border-box",
                      flexShrink: 0,
                    }}
                  />
                  <div
                    data-connector={hasNext ? idx + 1 : undefined}
                    style={{
                      width: lineThickness,
                      flex: 1,
                      backgroundColor: hasNext ? theme.accent_color : "transparent",
                      marginBottom: hasNext ? -bodyPx(s.rowGap) : 0,
                      ...(hasNext && nextConnOpacity < 1 ? { opacity: nextConnOpacity } : {}),
                    }}
                  />
                </div>

                <div
                  style={{
                    flex: 1,
                    minWidth: 0,
                    display: "flex",
                    flexDirection: "column",
                    gap: bodyPx(s.textGap),
                  }}
                >
                  <div
                    style={{
                      fontSize: bodyTextPx(s.periodFontSize),
                      fontWeight: 700,
                      lineHeight: s.periodLineHeight,
                      color: theme.primary_color,
                      overflowWrap: "anywhere",
                    }}
                  >
                    <SlideText path={`milestones.${idx}.period`} value={m.period} />
                  </div>
                  <div
                    style={{
                      fontSize: bodyTextPx(s.itemTitleFontSize),
                      fontWeight: 700,
                      lineHeight: s.itemTitleLineHeight,
                      color: theme.text_color,
                      overflowWrap: "anywhere",
                    }}
                  >
                    <SlideText path={`milestones.${idx}.title`} value={m.title} />
                  </div>
                  {m.description?.trim() && (
                    <div
                      style={{
                        fontSize: bodyTextPx(s.descFontSize),
                        lineHeight: s.descLineHeight,
                        color: theme.muted_text_color,
                        overflowWrap: "anywhere",
                      }}
                    >
                      <SlideText path={`milestones.${idx}.description`} value={m.description} />
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function CauseEffectMatrix({
  element,
  ctx,
}: {
  element: CauseEffectMatrixElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx } = ctx;
  const s = HUMANITIES_SIZES.causeEffect;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const isCauseEffect = element.mode !== "contrast";
  const centerWidth = isCauseEffect
    ? bodyPx(s.arrowColWidth)
    : Math.max(1, bodyPx(s.dividerWidth));
  const gridTemplateColumns = `minmax(0, 1fr) ${centerWidth}px minmax(0, 1fr)`;

  const headerCellStyle = (underlineColor: string): React.CSSProperties => ({
    boxSizing: "border-box",
    minWidth: 0,
    backgroundColor: theme.surface_color,
    borderBottom: `${Math.max(2, bodyPx(3))}px solid ${underlineColor}`,
    padding: `${bodyPx(s.headerPadY)}px ${bodyPx(s.cellPadX)}px`,
    fontSize: bodyTextPx(s.headerFontSize),
    fontWeight: 700,
    lineHeight: s.headerLineHeight,
    color: theme.primary_color,
    overflowWrap: "anywhere",
  });

  const bodyCellStyle: React.CSSProperties = {
    boxSizing: "border-box",
    minWidth: 0,
    backgroundColor: theme.surface_color,
    border: `1px solid ${border}`,
    borderRadius: bodyPx(10),
    padding: `${bodyPx(s.cellPadY)}px ${bodyPx(s.cellPadX)}px`,
    fontSize: bodyTextPx(s.cellFontSize),
    lineHeight: s.cellLineHeight,
    color: theme.text_color,
    display: "flex",
    alignItems: "center",
    overflowWrap: "anywhere",
  };

  return (
    <div
      data-element="cause_effect_matrix"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(HUMANITIES_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.rowGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      {/* Hàng tiêu đề hai cột */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns,
          gap: bodyPx(s.colGap),
          alignItems: "stretch",
        }}
      >
        <div style={headerCellStyle(theme.primary_color)}>
          <SlideText path="left_title" value={element.left_title} />
        </div>
        <div aria-hidden="true" />
        <div style={headerCellStyle(theme.accent_color)}>
          <SlideText path="right_title" value={element.right_title} />
        </div>
      </div>

      {/* Các hàng đối xứng: hai ô trong cùng hàng luôn cao bằng nhau */}
      {element.rows.map((row, idx) => (
        <div
          key={idx}
          style={{
            display: "grid",
            gridTemplateColumns,
            gap: bodyPx(s.colGap),
            alignItems: "stretch",
          }}
        >
          <div style={bodyCellStyle}>
            <SlideText path={`rows.${idx}.left`} value={row.left} />
          </div>
          {isCauseEffect ? (
            <div style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
              <HorizontalArrow
                color={theme.accent_color}
                height={bodyPx(s.arrowHeight)}
                arrowId={`row-${idx}`}
              />
            </div>
          ) : (
            <div
              aria-hidden="true"
              style={{ width: "100%", height: "100%", backgroundColor: border }}
            />
          )}
          <div style={bodyCellStyle}>
            <SlideText path={`rows.${idx}.right`} value={row.right} />
          </div>
        </div>
      ))}
    </div>
  );
}

export function SourceQuote({
  element,
  ctx,
}: {
  element: SourceQuoteElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx } = ctx;
  const showCitations = ctx.showCitations ?? true;
  const s = HUMANITIES_SIZES.sourceQuote;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const hasAttribution = Boolean(element.attribution?.trim());
  const hasSource = showCitations && Boolean(element.source_section_id?.trim());

  return (
    <div
      data-element="source_quote"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderLeft: `${Math.max(4, bodyPx(s.borderLeft))}px solid ${theme.primary_color}`,
        borderRadius: bodyPx(HUMANITIES_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      <div style={{ display: "flex", alignItems: "flex-start", gap: bodyPx(s.quoteMarkGap) }}>
        <span
          aria-hidden="true"
          style={{
            width: bodyPx(s.quoteMarkWidth),
            flexShrink: 0,
            fontFamily: "Georgia, serif",
            fontSize: bodyTextPx(s.quoteMarkSize),
            fontWeight: 700,
            lineHeight: 0.85,
            color: theme.accent_color,
            opacity: 0.65,
            userSelect: "none",
          }}
        >
          “
        </span>
        <div
          style={{
            flex: 1,
            minWidth: 0,
            fontSize: bodyTextPx(s.quoteFontSize),
            lineHeight: s.quoteLineHeight,
            color: theme.text_color,
            fontStyle: "italic",
            whiteSpace: "pre-wrap",
            overflowWrap: "anywhere",
          }}
        >
          <SlideText path="quote" value={element.quote} kind="multiline" />
        </div>
      </div>

      {(hasAttribution || hasSource) && (
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "baseline",
            justifyContent: "space-between",
            gap: bodyPx(12),
            paddingTop: bodyPx(s.footerPadTop),
            paddingLeft: bodyPx(s.quoteMarkWidth + s.quoteMarkGap),
            borderTop: `1px solid ${border}`,
          }}
        >
          {hasAttribution && (
            <span
              style={{
                fontSize: bodyTextPx(s.attrFontSize),
                fontWeight: 700,
                lineHeight: s.attrLineHeight,
                color: theme.primary_color,
                overflowWrap: "anywhere",
              }}
            >
              — <SlideText path="attribution" value={element.attribution} />
            </span>
          )}
          {hasSource && (
            <span
              style={{
                fontSize: bodyTextPx(s.sourceFontSize),
                fontFamily: theme.mono_font_family || "monospace",
                lineHeight: s.sourceLineHeight,
                color: theme.muted_text_color,
                overflowWrap: "anywhere",
              }}
            >
              Nguồn: {element.source_section_id!.trim()}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
