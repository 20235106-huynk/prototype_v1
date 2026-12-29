import React from "react";
import type {
  CodeSpotlightElement,
  ComplexityChipsElement,
  FlowDiagramElement,
  IoTraceElement,
} from "../../types/elements";
import type { ElementRenderContext } from "./StemElements";
import {
  CS_SIZES,
  classifyFlowEdges,
  codeGutterWidth,
  codeSpotlightLines,
  codeSpotlightStyle,
  flowConnectorWidth,
  flowDiagramDirection,
  validHighlightLines,
} from "./cs-fit.ts";

/** Mũi tên SVG ngang (trái sang phải) cho sơ đồ luồng và khung vào/ra. */
function HorizontalArrow({
  color,
  height,
  arrowId,
}: {
  color: string;
  height: number;
  arrowId?: string;
}) {
  return (
    <svg
      data-arrow={arrowId}
      width="100%"
      height={height}
      viewBox="0 0 64 20"
      fill="none"
      aria-hidden="true"
      style={{ display: "block", maxWidth: "100%" }}
    >
      <line x1="2" y1="10" x2="52" y2="10" stroke={color} strokeWidth="2.5" strokeLinecap="round" />
      <polygon points="50,4 62,10 50,16" fill={color} />
    </svg>
  );
}

/** Mũi tên SVG dọc (trên xuống dưới) khi xếp cột hẹp hoặc sơ đồ dọc. */
function VerticalArrow({
  color,
  height,
  arrowId,
}: {
  color: string;
  height: number;
  arrowId?: string;
}) {
  return (
    <svg
      data-arrow={arrowId}
      width={Math.max(16, Math.round(height * 0.72))}
      height={height}
      viewBox="0 0 20 28"
      fill="none"
      aria-hidden="true"
      style={{ display: "block", flexShrink: 0 }}
    >
      <line x1="10" y1="2" x2="10" y2="18" stroke={color} strokeWidth="2.5" strokeLinecap="round" />
      <polygon points="4,16 10,26 16,16" fill={color} />
    </svg>
  );
}

export function CodeSpotlight({
  element,
  ctx,
}: {
  element: CodeSpotlightElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx } = ctx;
  const s = CS_SIZES.codeSpotlight;
  const monoFont = theme.mono_font_family || "monospace";
  const border = theme.border_color || "rgba(148,163,184,0.28)";
  const lines = codeSpotlightLines(element.code);
  const style = codeSpotlightStyle(lines.length);
  const gutterW = codeGutterWidth(lines.length, style.fontSize);
  const highlights = validHighlightLines(element.highlight_lines, lines.length);
  const hasHighlights = highlights.size > 0;
  const dotSize = Math.max(6, bodyPx(s.dotSize));

  return (
    <div
      data-element="code_spotlight"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.code_background || "#020617",
        border: `1px solid ${border}`,
        borderRadius: bodyPx(CS_SIZES.radius),
        // Nền của thanh tiêu đề và chú thích phải theo góc bo.
        overflow: "hidden",
      }}
    >
      {/* Thanh tiêu đề kiểu IDE: ba chấm cửa sổ, tên file, huy hiệu ngôn ngữ */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: bodyPx(12),
          padding: `${bodyPx(s.barPadY)}px ${bodyPx(s.barPadX)}px`,
          borderBottom: "1px solid rgba(148,163,184,0.18)",
          backgroundColor: "rgba(255,255,255,0.04)",
          fontSize: bodyTextPx(s.barFontSize),
          lineHeight: 1.3,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: bodyPx(10), minWidth: 0 }}>
          <div style={{ display: "flex", alignItems: "center", gap: bodyPx(6), flexShrink: 0 }}>
            <span style={{ width: dotSize, height: dotSize, borderRadius: "50%", backgroundColor: "#f87171" }} />
            <span style={{ width: dotSize, height: dotSize, borderRadius: "50%", backgroundColor: "#fbbf24" }} />
            <span style={{ width: dotSize, height: dotSize, borderRadius: "50%", backgroundColor: "#4ade80" }} />
          </div>
          {element.filename?.trim() && (
            <span
              style={{
                fontFamily: monoFont,
                color: "#e2e8f0",
                fontWeight: 600,
                overflowWrap: "anywhere",
              }}
            >
              {element.filename}
            </span>
          )}
        </div>

        {element.language?.trim() && (
          <span
            style={{
              flexShrink: 0,
              fontFamily: monoFont,
              fontSize: bodyTextPx(s.barFontSize - 2),
              textTransform: "uppercase",
              letterSpacing: 1,
              color: "#cbd5e1",
              backgroundColor: "rgba(148,163,184,0.16)",
              padding: `${bodyPx(2)}px ${bodyPx(10)}px`,
              borderRadius: bodyPx(6),
            }}
          >
            {element.language}
          </span>
        )}
      </div>

      {/* Thân mã nguồn có số dòng. Nền code luôn tối nên màu ở đây không theo bảng màu. */}
      <div
        style={{
          padding: `${bodyPx(s.bodyPadY)}px ${bodyPx(s.bodyPadX)}px`,
          fontFamily: monoFont,
          fontSize: bodyTextPx(style.fontSize),
          lineHeight: style.lineHeight,
          color: "#e2e8f0",
        }}
      >
        {lines.map((line, idx) => {
          const lineNo = idx + 1;
          const isHighlighted = highlights.has(lineNo);
          const isDimmed = hasHighlights && !isHighlighted;
          return (
            <div
              key={lineNo}
              data-line={lineNo}
              data-dim={isDimmed ? "true" : undefined}
              style={{
                display: "flex",
                alignItems: "flex-start",
                gap: bodyPx(s.gutterGap),
                padding: `${bodyPx(s.linePadY)}px ${bodyPx(s.linePadX)}px`,
                borderLeft: `${Math.max(2, bodyPx(s.highlightBorder))}px solid ${
                  isHighlighted ? "#38bdf8" : "transparent"
                }`,
                backgroundColor: isHighlighted ? "rgba(56, 189, 248, 0.14)" : "transparent",
                borderRadius: bodyPx(6),
                opacity: isDimmed ? 0.56 : 1,
              }}
            >
              <span
                style={{
                  width: bodyPx(gutterW),
                  flexShrink: 0,
                  textAlign: "right",
                  color: isHighlighted ? "#e2e8f0" : "#94a3b8",
                  userSelect: "none",
                }}
              >
                {lineNo}
              </span>
              <span
                style={{
                  flex: 1,
                  minWidth: 0,
                  whiteSpace: "pre-wrap",
                  overflowWrap: "anywhere",
                  tabSize: 4,
                }}
              >
                {line || " "}
              </span>
            </div>
          );
        })}
      </div>

      {/* Chú thích cuối khối code */}
      {element.caption?.trim() && (
        <div
          style={{
            padding: `${bodyPx(s.captionPadY)}px ${bodyPx(s.captionPadX)}px`,
            borderTop: "1px solid rgba(148,163,184,0.18)",
            backgroundColor: "rgba(255,255,255,0.03)",
            fontSize: bodyTextPx(s.captionFontSize),
            lineHeight: s.captionLineHeight,
            color: "#cbd5e1",
            overflowWrap: "anywhere",
          }}
        >
          {element.caption}
        </div>
      )}
    </div>
  );
}

export function IoTrace({
  element,
  ctx,
}: {
  element: IoTraceElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth } = ctx;
  const s = CS_SIZES.ioTrace;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const monoFont = theme.mono_font_family || "monospace";
  const isVertical = contentWidth < CS_SIZES.narrowWidth;
  const inputLabel = element.input_label?.trim() || "Đầu vào";
  const outputLabel = element.output_label?.trim() || "Đầu ra";

  const renderPanel = (label: string, raw: string, accentColor: string) => {
    const isEmpty = !raw.trim();
    return (
      <div
        style={{
          boxSizing: "border-box",
          minWidth: 0,
          backgroundColor: theme.background_color,
          border: `1px solid ${border}`,
          borderRadius: bodyPx(12),
          padding: `${bodyPx(s.panelPadY)}px ${bodyPx(s.panelPadX)}px`,
          display: "flex",
          flexDirection: "column",
          gap: bodyPx(s.labelGap),
        }}
      >
        <div
          style={{
            fontSize: bodyTextPx(s.labelFontSize),
            fontWeight: 700,
            lineHeight: s.labelLineHeight,
            color: accentColor,
          }}
        >
          {label}
        </div>
        <div
          style={{
            fontFamily: monoFont,
            fontSize: bodyTextPx(s.textFontSize),
            lineHeight: s.textLineHeight,
            color: isEmpty ? theme.muted_text_color : theme.text_color,
            fontStyle: isEmpty ? "italic" : "normal",
            whiteSpace: "pre-wrap",
            overflowWrap: "anywhere",
            tabSize: 4,
          }}
        >
          {isEmpty ? "(trống)" : raw}
        </div>
      </div>
    );
  };

  return (
    <div
      data-element="io_trace"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(CS_SIZES.radius),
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
          {element.title}
        </div>
      )}

      {isVertical ? (
        <div style={{ display: "flex", flexDirection: "column", gap: bodyPx(s.panelGap) }}>
          {renderPanel(inputLabel, element.input, theme.primary_color)}
          <div style={{ display: "flex", justifyContent: "center" }}>
            <VerticalArrow color={theme.accent_color} height={bodyPx(s.arrowVerticalHeight)} />
          </div>
          {renderPanel(outputLabel, element.output, theme.accent_color)}
        </div>
      ) : (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: `minmax(0, 1fr) ${bodyPx(s.arrowWidth)}px minmax(0, 1fr)`,
            gap: bodyPx(s.panelGap),
            alignItems: "stretch",
          }}
        >
          {renderPanel(inputLabel, element.input, theme.primary_color)}
          <div style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
            <HorizontalArrow color={theme.accent_color} height={bodyPx(24)} />
          </div>
          {renderPanel(outputLabel, element.output, theme.accent_color)}
        </div>
      )}

      {element.note?.trim() && (
        <div
          style={{
            fontSize: bodyTextPx(s.noteFontSize),
            lineHeight: s.noteLineHeight,
            color: theme.muted_text_color,
          }}
        >
          {element.note}
        </div>
      )}
    </div>
  );
}

export function FlowDiagram({
  element,
  ctx,
}: {
  element: FlowDiagramElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth } = ctx;
  const s = CS_SIZES.flowDiagram;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const direction = flowDiagramDirection(element, contentWidth);
  const { adjacent, extra } = classifyFlowEdges(element.nodes, element.edges);
  const connW = flowConnectorWidth(element.nodes.length);

  const renderNode = (node: FlowDiagramElement["nodes"][number]) => (
    <div
      key={node.id}
      data-node={node.id}
      style={{
        boxSizing: "border-box",
        minWidth: 0,
        width: "100%",
        backgroundColor: theme.background_color,
        border: `1px solid ${border}`,
        borderTop: `${Math.max(3, bodyPx(4))}px solid ${theme.primary_color}`,
        borderRadius: bodyPx(12),
        padding: `${bodyPx(s.nodePadY)}px ${bodyPx(s.nodePadX)}px`,
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        gap: bodyPx(s.nodeSublabelGap),
      }}
    >
      <div
        style={{
          fontSize: bodyTextPx(s.nodeLabelFontSize),
          fontWeight: 700,
          lineHeight: s.nodeLabelLineHeight,
          color: theme.text_color,
          overflowWrap: "anywhere",
        }}
      >
        {node.label}
      </div>
      {node.sublabel?.trim() && (
        <div
          style={{
            fontSize: bodyTextPx(s.nodeSublabelFontSize),
            lineHeight: s.nodeSublabelLineHeight,
            color: theme.muted_text_color,
            overflowWrap: "anywhere",
          }}
        >
          {node.sublabel}
        </div>
      )}
    </div>
  );

  const gridTemplateColumns = element.nodes
    .map((_, i) =>
      i < element.nodes.length - 1 ? `minmax(0, 1fr) ${bodyPx(connW)}px` : "minmax(0, 1fr)"
    )
    .join(" ");

  return (
    <div
      data-element="flow_diagram"
      data-direction={direction}
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(CS_SIZES.radius),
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
          {element.title}
        </div>
      )}

      {direction === "horizontal" ? (
        <div
          style={{
            display: "grid",
            gridTemplateColumns,
            gap: bodyPx(s.connectorGap),
            alignItems: "stretch",
          }}
        >
          {element.nodes.map((node, idx) => {
            const edge = idx < adjacent.length ? adjacent[idx] : null;
            return (
              <React.Fragment key={node.id}>
                {renderNode(node)}
                {idx < element.nodes.length - 1 && (
                  <div
                    style={{
                      minWidth: 0,
                      display: "flex",
                      flexDirection: "column",
                      alignItems: "center",
                      justifyContent: "center",
                      gap: bodyPx(4),
                    }}
                  >
                    {edge && (
                      <>
                        {edge.label?.trim() && (
                          <span
                            style={{
                              fontSize: bodyTextPx(s.edgeLabelFontSize),
                              lineHeight: s.edgeLabelLineHeight,
                              color: theme.accent_color,
                              fontWeight: 600,
                              textAlign: "center",
                              width: "100%",
                              overflowWrap: "anywhere",
                            }}
                          >
                            {edge.label}
                          </span>
                        )}
                        <HorizontalArrow
                          color={theme.accent_color}
                          height={bodyPx(s.arrowHeight)}
                          arrowId={`${edge.from}->${edge.to}`}
                        />
                      </>
                    )}
                  </div>
                )}
              </React.Fragment>
            );
          })}
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column" }}>
          {element.nodes.map((node, idx) => {
            const edge = idx < adjacent.length ? adjacent[idx] : null;
            return (
              <React.Fragment key={node.id}>
                {renderNode(node)}
                {idx < element.nodes.length - 1 &&
                  (edge ? (
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        gap: bodyPx(8),
                        padding: `${bodyPx(s.verticalConnectorPadY)}px 0`,
                      }}
                    >
                      <VerticalArrow
                        color={theme.accent_color}
                        height={bodyPx(s.verticalArrowHeight)}
                        arrowId={`${edge.from}->${edge.to}`}
                      />
                      {edge.label?.trim() && (
                        <span
                          style={{
                            fontSize: bodyTextPx(s.edgeLabelFontSize),
                            lineHeight: s.edgeLabelLineHeight,
                            color: theme.accent_color,
                            fontWeight: 600,
                            overflowWrap: "anywhere",
                          }}
                        >
                          {edge.label}
                        </span>
                      )}
                    </div>
                  ) : (
                    <div style={{ height: bodyPx(s.verticalEmptyGap) }} />
                  ))}
              </React.Fragment>
            );
          })}
        </div>
      )}

      {extra.length > 0 && (
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: bodyPx(s.extraGap),
            paddingTop: bodyPx(4),
            borderTop: `1px solid ${border}`,
          }}
        >
          {extra.map((line, idx) => (
            <div
              key={idx}
              style={{
                fontSize: bodyTextPx(s.extraFontSize),
                lineHeight: s.extraLineHeight,
                color: theme.muted_text_color,
                overflowWrap: "anywhere",
              }}
            >
              {line}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function ComplexityChips({
  element,
  ctx,
}: {
  element: ComplexityChipsElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth } = ctx;
  const s = CS_SIZES.complexity;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const monoFont = theme.mono_font_family || "monospace";
  const isNarrow = contentWidth < CS_SIZES.narrowWidth;
  const hasPros = element.pros.length > 0;
  const hasTradeoffs = element.tradeoffs.length > 0;
  const twoCols = !isNarrow && hasPros && hasTradeoffs;

  const renderChip = (label: string, value: string, accentColor: string) => (
    <div
      style={{
        boxSizing: "border-box",
        minWidth: 0,
        backgroundColor: theme.background_color,
        border: `1px solid ${border}`,
        borderLeft: `${Math.max(4, bodyPx(5))}px solid ${accentColor}`,
        borderRadius: bodyPx(12),
        padding: `${bodyPx(s.chipPadY)}px ${bodyPx(s.chipPadX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.chipLabelGap),
      }}
    >
      <div
        style={{
          fontSize: bodyTextPx(s.chipLabelFontSize),
          fontWeight: 700,
          lineHeight: s.chipLabelLineHeight,
          color: accentColor,
        }}
      >
        {label}
      </div>
      <div
        style={{
          fontFamily: monoFont,
          fontSize: bodyTextPx(s.chipValueFontSize),
          fontWeight: 700,
          lineHeight: s.chipValueLineHeight,
          color: theme.text_color,
          overflowWrap: "anywhere",
        }}
      >
        {value}
      </div>
    </div>
  );

  const renderColumn = (title: string, items: string[], accentColor: string, marker: string) => (
    <div
      style={{
        boxSizing: "border-box",
        minWidth: 0,
        backgroundColor: theme.background_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(12),
        padding: `${bodyPx(s.colPadY)}px ${bodyPx(s.colPadX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.colTitleGap),
      }}
    >
      <div
        style={{
          fontSize: bodyTextPx(s.colTitleFontSize),
          fontWeight: 700,
          lineHeight: s.colTitleLineHeight,
          color: accentColor,
        }}
      >
        {title}
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: bodyPx(s.itemRowGap) }}>
        {items.map((item, idx) => (
          <div
            key={idx}
            style={{
              display: "flex",
              alignItems: "flex-start",
              gap: bodyPx(s.itemGap),
              fontSize: bodyTextPx(s.itemFontSize),
              lineHeight: s.itemLineHeight,
              color: theme.text_color,
            }}
          >
            <span
              style={{
                width: bodyPx(s.markerWidth),
                flexShrink: 0,
                color: accentColor,
                fontWeight: 700,
              }}
            >
              {marker}
            </span>
            <span style={{ flex: 1, minWidth: 0, overflowWrap: "anywhere" }}>{item}</span>
          </div>
        ))}
      </div>
    </div>
  );

  return (
    <div
      data-element="complexity_chips"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(CS_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      <div
        style={{
          display: "grid",
          gridTemplateColumns: isNarrow ? "minmax(0, 1fr)" : "repeat(2, minmax(0, 1fr))",
          gap: bodyPx(s.chipGap),
        }}
      >
        {renderChip("Thời gian", element.time_complexity, theme.primary_color)}
        {renderChip("Bộ nhớ", element.space_complexity, theme.accent_color)}
      </div>

      {(hasPros || hasTradeoffs) && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: twoCols ? "repeat(2, minmax(0, 1fr))" : "minmax(0, 1fr)",
            gap: bodyPx(s.colGap),
          }}
        >
          {hasPros && renderColumn("Ưu điểm", element.pros, theme.primary_color, "✓")}
          {hasTradeoffs && renderColumn("Đánh đổi", element.tradeoffs, theme.warning_color, "–")}
        </div>
      )}
    </div>
  );
}
