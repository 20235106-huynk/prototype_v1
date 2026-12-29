import type {
  CodeSpotlightElement,
  ComplexityChipsElement,
  FlowDiagramEdge,
  FlowDiagramElement,
  FlowDiagramNode,
  IoTraceElement,
} from "../../types/elements";
import { BOLD_RATIO, MONO_RATIO, countLines, sum } from "../text-metrics.ts";

/** Ngưỡng bề rộng cột (khung 1920): hẹp hơn (cạnh hình) thì chuyển sang xếp dọc. */
export const NARROW_COLUMN_WIDTH = 1100;

/** Số đo cố định (theo khung 1920) dùng chung cho CsElements và hàm ước chiều cao. Chỉ sửa ở đây. */
export const CS_SIZES = {
  narrowWidth: NARROW_COLUMN_WIDTH,
  radius: 16,
  codeSpotlight: {
    barPadX: 20,
    barPadY: 10,
    barFontSize: 18,
    dotSize: 12,
    bodyPadX: 16,
    bodyPadY: 14,
    linePadX: 12,
    linePadY: 3,
    highlightBorder: 4,
    gutterGap: 16,
    shortFontSize: 23,
    shortLineHeight: 1.48,
    longFontSize: 19,
    longLineHeight: 1.35,
    longLineThreshold: 10,
    captionPadX: 20,
    captionPadY: 12,
    captionFontSize: 21,
    captionLineHeight: 1.38,
  },
  ioTrace: {
    padX: 24,
    padY: 18,
    sectionGap: 12,
    titleFontSize: 26,
    titleLineHeight: 1.32,
    panelGap: 14,
    arrowWidth: 36,
    arrowVerticalHeight: 28,
    panelPadX: 18,
    panelPadY: 14,
    labelFontSize: 20,
    labelLineHeight: 1.32,
    labelGap: 8,
    textFontSize: 23,
    textLineHeight: 1.42,
    noteFontSize: 21,
    noteLineHeight: 1.38,
  },
  flowDiagram: {
    padX: 24,
    padY: 18,
    sectionGap: 14,
    titleFontSize: 26,
    titleLineHeight: 1.32,
    nodePadX: 14,
    nodePadY: 14,
    nodeLabelFontSize: 24,
    nodeLabelLineHeight: 1.35,
    nodeSublabelFontSize: 21,
    nodeSublabelLineHeight: 1.35,
    nodeSublabelGap: 6,
    edgeLabelFontSize: 18,
    edgeLabelLineHeight: 1.25,
    connectorGap: 6,
    connectorWidthWide: 104,
    connectorWidthCompact: 84,
    arrowHeight: 20,
    verticalArrowHeight: 32,
    verticalConnectorPadY: 6,
    verticalEmptyGap: 14,
    extraGap: 6,
    extraFontSize: 20,
    extraLineHeight: 1.35,
  },
  complexity: {
    padX: 24,
    padY: 18,
    sectionGap: 14,
    chipGap: 14,
    chipPadX: 18,
    chipPadY: 12,
    chipLabelFontSize: 19,
    chipLabelLineHeight: 1.3,
    chipLabelGap: 4,
    chipValueFontSize: 24,
    chipValueLineHeight: 1.32,
    colGap: 16,
    colPadX: 18,
    colPadY: 14,
    colTitleFontSize: 22,
    colTitleLineHeight: 1.32,
    colTitleGap: 10,
    itemFontSize: 23,
    itemLineHeight: 1.4,
    itemGap: 10,
    itemRowGap: 8,
    markerWidth: 22,
  },
} as const;

export type CsElement =
  | CodeSpotlightElement
  | IoTraceElement
  | FlowDiagramElement
  | ComplexityChipsElement;

/** Tách code thành từng dòng, bỏ các dòng trống ở cuối file. */
export function codeSpotlightLines(code: string): string[] {
  return code.replace(/\r\n/g, "\n").replace(/\n+$/, "").split("\n");
}

/** Cỡ chữ và chiều cao dòng của code_spotlight: trên 10 dòng dùng 19px, còn lại 23px. */
export function codeSpotlightStyle(lineCount: number): { fontSize: number; lineHeight: number } {
  const s = CS_SIZES.codeSpotlight;
  return lineCount > s.longLineThreshold
    ? { fontSize: s.longFontSize, lineHeight: s.longLineHeight }
    : { fontSize: s.shortFontSize, lineHeight: s.shortLineHeight };
}

/** Bề rộng cột số dòng (khung 1920), đủ chứa số dòng lớn nhất. */
export function codeGutterWidth(lineCount: number, fontSize: number): number {
  const digits = Math.max(2, String(lineCount).length);
  return Math.ceil(digits * fontSize * MONO_RATIO + 14);
}

/** Tập số dòng hợp lệ (1..lineCount) cần tô sáng; rỗng thì không làm mờ dòng nào. */
export function validHighlightLines(
  highlightLines: number[] | undefined,
  lineCount: number
): Set<number> {
  const valid = new Set<number>();
  if (!highlightLines?.length) return valid;
  for (const n of highlightLines) {
    if (Number.isInteger(n) && n >= 1 && n <= lineCount) {
      valid.add(n);
    }
  }
  return valid;
}

/** Hướng vẽ sơ đồ luồng: dọc khi khai báo vertical hoặc khi nằm cột hẹp cạnh hình. */
export function flowDiagramDirection(
  el: Pick<FlowDiagramElement, "direction">,
  width: number
): "horizontal" | "vertical" {
  return el.direction === "vertical" || width < CS_SIZES.narrowWidth ? "vertical" : "horizontal";
}

/** Bề rộng ô mũi tên ngang (khung 1920): thu gọn hơn khi có 5 nút để chừa chỗ cho chữ trong nút. */
export function flowConnectorWidth(nodeCount: number): number {
  return nodeCount >= 5
    ? CS_SIZES.flowDiagram.connectorWidthCompact
    : CS_SIZES.flowDiagram.connectorWidthWide;
}

export interface FlowEdgeLayout {
  /** Cạnh nối trực tiếp từ nút i tới i+1 (null nếu không có cạnh nối hai nút đó). */
  adjacent: (FlowDiagramEdge | null)[];
  /** Các cạnh nhảy cóc hoặc quay lại, hiển thị thành dòng chữ bên dưới sơ đồ. */
  extra: string[];
}

/** Phân loại cạnh sơ đồ: không có edges thì nối lần lượt các nút kề nhau. */
export function classifyFlowEdges(
  nodes: FlowDiagramNode[],
  edges: FlowDiagramEdge[] | undefined
): FlowEdgeLayout {
  const slotCount = Math.max(0, nodes.length - 1);
  if (!edges || edges.length === 0) {
    const adjacent: (FlowDiagramEdge | null)[] = [];
    for (let i = 0; i < slotCount; i += 1) {
      adjacent.push({ from: nodes[i].id, to: nodes[i + 1].id });
    }
    return { adjacent, extra: [] };
  }

  const indexById = new Map<string, number>();
  const labelById = new Map<string, string>();
  nodes.forEach((node, idx) => {
    indexById.set(node.id, idx);
    labelById.set(node.id, node.label);
  });

  const adjacent: (FlowDiagramEdge | null)[] = Array(slotCount).fill(null);
  const extra: string[] = [];

  for (const edge of edges) {
    const fromIdx = indexById.get(edge.from);
    const toIdx = indexById.get(edge.to);
    if (
      fromIdx !== undefined &&
      toIdx !== undefined &&
      toIdx === fromIdx + 1 &&
      !adjacent[fromIdx]
    ) {
      adjacent[fromIdx] = edge;
    } else {
      const fromLabel = labelById.get(edge.from) ?? edge.from;
      const toLabel = labelById.get(edge.to) ?? edge.to;
      const label = edge.label?.trim();
      extra.push(label ? `${fromLabel} → ${toLabel}: ${label}` : `${fromLabel} → ${toLabel}`);
    }
  }

  return { adjacent, extra };
}

function codeSpotlightHeight(el: CodeSpotlightElement, width: number, scale: number): number {
  const s = CS_SIZES.codeSpotlight;
  const lines = codeSpotlightLines(el.code);
  const style = codeSpotlightStyle(lines.length);
  const fontSize = style.fontSize * scale;
  const gutterW = codeGutterWidth(lines.length, style.fontSize);

  const barH = (2 * s.barPadY + s.barFontSize * 1.4) * scale + 2;
  const codeTextW = Math.max(
    120,
    width - 2 - (2 * s.bodyPadX + 2 * s.linePadX + s.highlightBorder + gutterW + s.gutterGap) * scale
  );

  let codeLinesTotal = 0;
  for (const line of lines) {
    const expanded = line.replace(/\t/g, "    ");
    codeLinesTotal += countLines(expanded, codeTextW, fontSize, MONO_RATIO);
  }
  const codeBodyH =
    2 * s.bodyPadY * scale +
    codeLinesTotal * fontSize * style.lineHeight +
    lines.length * 2 * s.linePadY * scale;

  let captionH = 0;
  if (el.caption?.trim()) {
    const capSize = s.captionFontSize * scale;
    const capW = Math.max(120, width - 2 - 2 * s.captionPadX * scale);
    captionH =
      2 * s.captionPadY * scale +
      2 +
      countLines(el.caption, capW, capSize) * capSize * s.captionLineHeight;
  }

  return 3 + barH + codeBodyH + captionH;
}

function ioTraceHeight(el: IoTraceElement, width: number, scale: number): number {
  const s = CS_SIZES.ioTrace;
  const isVertical = width < CS_SIZES.narrowWidth;
  const innerWidth = width - 2 * s.padX * scale - 2;
  const parts: number[] = [];

  if (el.title?.trim()) {
    const titleSize = s.titleFontSize * scale;
    parts.push(countLines(el.title, innerWidth, titleSize, BOLD_RATIO) * titleSize * s.titleLineHeight);
  }

  const panelW = isVertical
    ? innerWidth
    : (innerWidth - (s.arrowWidth + 2 * s.panelGap) * scale) / 2;
  const panelInnerW = Math.max(100, panelW - 2 * s.panelPadX * scale - 2);
  const labelSize = s.labelFontSize * scale;
  const textSize = s.textFontSize * scale;

  const panelHeight = (label: string, raw: string) => {
    const labelH = countLines(label, panelInnerW, labelSize, BOLD_RATIO) * labelSize * s.labelLineHeight;
    const content = raw.trim() ? raw.replace(/\r\n/g, "\n").replace(/\t/g, "    ") : "(trống)";
    const textH = countLines(content, panelInnerW, textSize, MONO_RATIO) * textSize * s.textLineHeight;
    return 2 * s.panelPadY * scale + 3 + labelH + s.labelGap * scale + textH;
  };

  const inH = panelHeight(el.input_label?.trim() || "Đầu vào", el.input);
  const outH = panelHeight(el.output_label?.trim() || "Đầu ra", el.output);

  if (isVertical) {
    parts.push(inH + outH + (s.arrowVerticalHeight + 2 * s.panelGap) * scale);
  } else {
    parts.push(Math.max(inH, outH));
  }

  if (el.note?.trim()) {
    const noteSize = s.noteFontSize * scale;
    parts.push(countLines(el.note, innerWidth, noteSize) * noteSize * s.noteLineHeight);
  }

  return 2 * s.padY * scale + 3 + sum(parts) + s.sectionGap * scale * (parts.length - 1);
}

function flowDiagramHeight(el: FlowDiagramElement, width: number, scale: number): number {
  const s = CS_SIZES.flowDiagram;
  const direction = flowDiagramDirection(el, width);
  const innerWidth = width - 2 * s.padX * scale - 2;
  const { adjacent, extra } = classifyFlowEdges(el.nodes, el.edges);
  const parts: number[] = [];

  if (el.title?.trim()) {
    const titleSize = s.titleFontSize * scale;
    parts.push(countLines(el.title, innerWidth, titleSize, BOLD_RATIO) * titleSize * s.titleLineHeight);
  }

  const labelSize = s.nodeLabelFontSize * scale;
  const subSize = s.nodeSublabelFontSize * scale;
  const edgeLabelSize = s.edgeLabelFontSize * scale;

  const nodeHeight = (node: FlowDiagramNode, nodeW: number) => {
    const nodeInnerW = Math.max(60, nodeW - 2 * s.nodePadX * scale - 2);
    let h =
      2 * s.nodePadY * scale +
      6 +
      countLines(node.label, nodeInnerW, labelSize, BOLD_RATIO) * labelSize * s.nodeLabelLineHeight;
    if (node.sublabel?.trim()) {
      h +=
        s.nodeSublabelGap * scale +
        countLines(node.sublabel, nodeInnerW, subSize) * subSize * s.nodeSublabelLineHeight;
    }
    return h;
  };

  if (direction === "horizontal") {
    const connW = flowConnectorWidth(el.nodes.length);
    const totalConnectors = Math.max(0, el.nodes.length - 1);
    const nodeW =
      (innerWidth - totalConnectors * (connW + 2 * s.connectorGap) * scale) /
      Math.max(1, el.nodes.length);
    const nodeHeights = el.nodes.map((node) => nodeHeight(node, nodeW));
    const connHeights = adjacent.map((edge) => {
      if (!edge) return s.arrowHeight * scale;
      const edgeTextH = edge.label?.trim()
        ? countLines(edge.label, Math.max(40, connW * scale), edgeLabelSize) *
            edgeLabelSize *
            s.edgeLabelLineHeight +
          4 * scale
        : 0;
      return edgeTextH + s.arrowHeight * scale;
    });
    parts.push(Math.max(0, ...nodeHeights, ...connHeights));
  } else {
    let total = 0;
    for (let i = 0; i < el.nodes.length; i += 1) {
      total += nodeHeight(el.nodes[i], innerWidth);
      if (i < adjacent.length) {
        const edge = adjacent[i];
        if (edge) {
          const edgeTextH = edge.label?.trim()
            ? countLines(edge.label, Math.max(100, innerWidth - 48 * scale), edgeLabelSize) *
              edgeLabelSize *
              s.edgeLabelLineHeight
            : 0;
          total +=
            2 * s.verticalConnectorPadY * scale + Math.max(s.verticalArrowHeight * scale, edgeTextH);
        } else {
          total += s.verticalEmptyGap * scale;
        }
      }
    }
    parts.push(total);
  }

  if (extra.length > 0) {
    const extraSize = s.extraFontSize * scale;
    const extraLines = extra.map(
      (line) => countLines(line, innerWidth, extraSize) * extraSize * s.extraLineHeight
    );
    parts.push(5 * scale + sum(extraLines) + s.extraGap * scale * (extra.length - 1));
  }

  return 2 * s.padY * scale + 3 + sum(parts) + s.sectionGap * scale * (parts.length - 1);
}

function complexityChipsHeight(el: ComplexityChipsElement, width: number, scale: number): number {
  const s = CS_SIZES.complexity;
  const isNarrow = width < CS_SIZES.narrowWidth;
  const innerWidth = width - 2 * s.padX * scale - 2;
  const parts: number[] = [];

  const chipW = isNarrow ? innerWidth : (innerWidth - s.chipGap * scale) / 2;
  const chipInnerW = Math.max(100, chipW - (2 * s.chipPadX + 5) * scale - 2);
  const chipValueSize = s.chipValueFontSize * scale;
  const chipHeight = (value: string) =>
    2 * s.chipPadY * scale +
    3 +
    s.chipLabelFontSize * s.chipLabelLineHeight * scale +
    s.chipLabelGap * scale +
    countLines(value, chipInnerW, chipValueSize, MONO_RATIO) * chipValueSize * s.chipValueLineHeight;

  const timeH = chipHeight(el.time_complexity);
  const spaceH = chipHeight(el.space_complexity);
  parts.push(isNarrow ? timeH + s.chipGap * scale + spaceH : Math.max(timeH, spaceH));

  const hasPros = el.pros.length > 0;
  const hasTradeoffs = el.tradeoffs.length > 0;
  if (hasPros || hasTradeoffs) {
    const twoCols = !isNarrow && hasPros && hasTradeoffs;
    const colW = twoCols ? (innerWidth - s.colGap * scale) / 2 : innerWidth;
    const colInnerW = Math.max(100, colW - 2 * s.colPadX * scale - 2);
    const itemTextW = Math.max(80, colInnerW - (s.markerWidth + s.itemGap) * scale);
    const itemSize = s.itemFontSize * scale;

    const colHeight = (items: string[]) => {
      const itemHeights = items.map(
        (item) => countLines(item, itemTextW, itemSize) * itemSize * s.itemLineHeight
      );
      return (
        2 * s.colPadY * scale +
        3 +
        s.colTitleFontSize * s.colTitleLineHeight * scale +
        s.colTitleGap * scale +
        sum(itemHeights) +
        s.itemRowGap * scale * Math.max(0, items.length - 1)
      );
    };

    if (twoCols) {
      parts.push(Math.max(colHeight(el.pros), colHeight(el.tradeoffs)));
    } else if (hasPros && hasTradeoffs) {
      parts.push(colHeight(el.pros) + s.colGap * scale + colHeight(el.tradeoffs));
    } else {
      parts.push(colHeight(hasPros ? el.pros : el.tradeoffs));
    }
  }

  return 2 * s.padY * scale + 3 + sum(parts) + s.sectionGap * scale * (parts.length - 1);
}

/** Ước chiều cao một khối nhóm CNTT ở tỉ lệ scale, tính dư để không tràn khung. */
export function csElementHeight(el: CsElement, width: number, scale: number): number {
  switch (el.type) {
    case "code_spotlight":
      return codeSpotlightHeight(el, width, scale);
    case "io_trace":
      return ioTraceHeight(el, width, scale);
    case "flow_diagram":
      return flowDiagramHeight(el, width, scale);
    case "complexity_chips":
      return complexityChipsHeight(el, width, scale);
  }
}

/** Cỡ chữ chính (trước khi thu) của một khối CNTT, tách riêng chữ thường và code. */
export function csElementFontSizes(el: CsElement): { text: number[]; code: number[] } {
  switch (el.type) {
    case "code_spotlight": {
      const lines = codeSpotlightLines(el.code);
      return { text: [], code: [codeSpotlightStyle(lines.length).fontSize] };
    }
    case "io_trace":
      return { text: [CS_SIZES.ioTrace.textFontSize], code: [] };
    case "flow_diagram":
      return { text: [CS_SIZES.flowDiagram.nodeLabelFontSize], code: [] };
    case "complexity_chips": {
      const sizes: number[] = [CS_SIZES.complexity.chipValueFontSize];
      if (el.pros.length > 0 || el.tradeoffs.length > 0) {
        sizes.push(CS_SIZES.complexity.itemFontSize);
      }
      return { text: sizes, code: [] };
    }
  }
}
