import type { BloomLevel } from "./slide";

export type BackgroundMotif =
  | "none"
  | "blueprint_grid"
  | "terminal_dots"
  | "editorial_lines"
  | "clean_cards";

/* ===== 1. Toán – Lý – Hóa – Kỹ thuật (STEM) ===== */

export interface TheoremBoxElement {
  type: "theorem_box";
  kind: "theorem" | "definition" | "law" | "corollary";
  title: string;
  hypothesis: string;
  conclusion: string;
}

export interface FormulaLegendItem {
  symbol: string;
  meaning: string;
  unit?: string | null;
}

export interface FormulaLegendElement {
  type: "formula_legend";
  formula_latex: string;
  items: FormulaLegendItem[];
}

export interface StepDerivationStep {
  expression: string;
  note?: string | null;
}

export interface StepDerivationElement {
  type: "step_derivation";
  title?: string | null;
  steps: StepDerivationStep[];
}

export interface PitfallAlertElement {
  type: "pitfall_alert";
  title?: string | null;
  warning: string;
  correction?: string | null;
}

/* ===== 2. CNTT & Lập trình ===== */

export interface CodeSpotlightElement {
  type: "code_spotlight";
  code: string;
  language?: string | null;
  filename?: string | null;
  highlight_lines?: number[];
}

export interface IoTraceElement {
  type: "io_trace";
  input_label?: string | null;
  input_value: string;
  output_label?: string | null;
  output_value: string;
  explanation?: string | null;
}

export interface FlowDiagramNode {
  id: string;
  label: string;
  sublabel?: string | null;
}

export interface FlowDiagramEdge {
  from: string;
  to: string;
  label?: string | null;
}

export interface FlowDiagramElement {
  type: "flow_diagram";
  title?: string | null;
  nodes: FlowDiagramNode[];
  edges: FlowDiagramEdge[];
}

export interface ComplexityChipsElement {
  type: "complexity_chips";
  time_complexity: string;
  space_complexity: string;
  pros?: string[];
  tradeoffs?: string[];
}

/* ===== 3. Kinh tế – Xã hội – Pháp luật – Quản trị ===== */

export interface StatCardItem {
  value: string;
  label: string;
  citation?: string | null;
}

export interface StatCardsElement {
  type: "stat_cards";
  items: StatCardItem[];
}

export interface TimelineEventItem {
  marker: string;
  title: string;
  description?: string | null;
}

export interface TimelineStripElement {
  type: "timeline_strip";
  title?: string | null;
  events: TimelineEventItem[];
}

export interface CauseEffectMatrixElement {
  type: "cause_effect_matrix";
  mode: "cause_effect" | "compare";
  left_title: string;
  left_items: string[];
  right_title: string;
  right_items: string[];
}

export interface SourceQuoteElement {
  type: "source_quote";
  quote: string;
  source?: string | null;
  section_code?: string | null;
}

/* ===== 4. Ngoại ngữ ===== */

export interface VocabCardElement {
  type: "vocab_card";
  word: string;
  part_of_speech?: string | null;
  ipa?: string | null;
  meaning: string;
  example: string;
}

export interface GrammarPatternToken {
  label: string;
  role?: string | null;
}

export interface GrammarPatternElement {
  type: "grammar_pattern";
  title?: string | null;
  tokens: GrammarPatternToken[];
  note?: string | null;
}

export interface DialogueTurn {
  speaker: string;
  text: string;
  translation?: string | null;
}

export interface DialogueBubblesElement {
  type: "dialogue_bubbles";
  turns: DialogueTurn[];
}

export interface ErrorCorrectionPairElement {
  type: "error_correction_pair";
  incorrect: string;
  correct: string;
  explanation?: string | null;
}

/* ===== 5. Dùng chung cho mọi môn ===== */

export interface ObjectiveListItem {
  text: string;
  bloom_level?: BloomLevel;
}

export interface ObjectiveListElement {
  type: "objective_list";
  title?: string | null;
  items: ObjectiveListItem[];
}

export interface KeyTakeawaysElement {
  type: "key_takeaways";
  title?: string | null;
  items: string[];
}

export interface MiniQuizElement {
  type: "mini_quiz";
  question: string;
  options: string[];
  correct_index: number;
  explanation?: string | null;
}

export type SlideElement =
  | TheoremBoxElement
  | FormulaLegendElement
  | StepDerivationElement
  | PitfallAlertElement
  | CodeSpotlightElement
  | IoTraceElement
  | FlowDiagramElement
  | ComplexityChipsElement
  | StatCardsElement
  | TimelineStripElement
  | CauseEffectMatrixElement
  | SourceQuoteElement
  | VocabCardElement
  | GrammarPatternElement
  | DialogueBubblesElement
  | ErrorCorrectionPairElement
  | ObjectiveListElement
  | KeyTakeawaysElement
  | MiniQuizElement;

export type SlideElementType = SlideElement["type"];

export const SLIDE_ELEMENT_META: Record<
  SlideElementType,
  { label: string; group: string }
> = {
  theorem_box: { label: "Khung Định lý / Định luật", group: "STEM" },
  formula_legend: { label: "Giải phẫu công thức", group: "STEM" },
  step_derivation: { label: "Biến đổi từng bước", group: "STEM" },
  pitfall_alert: { label: "Cảnh báo lỗi thường gặp", group: "STEM" },
  code_spotlight: { label: "Khung mã nguồn tô sáng dòng", group: "CNTT" },
  io_trace: { label: "Hộp Input → Output", group: "CNTT" },
  flow_diagram: { label: "Sơ đồ khối kiến trúc", group: "CNTT" },
  complexity_chips: { label: "Nhãn độ phức tạp & Đánh đổi", group: "CNTT" },
  stat_cards: { label: "Thẻ số liệu nổi bật", group: "Kinh tế – Xã hội" },
  timeline_strip: { label: "Trục thời gian", group: "Kinh tế – Xã hội" },
  cause_effect_matrix: { label: "Khung Nhân – Quả / Đối chiếu", group: "Kinh tế – Xã hội" },
  source_quote: { label: "Khung trích dẫn nguồn", group: "Kinh tế – Xã hội" },
  vocab_card: { label: "Thẻ từ vựng", group: "Ngoại ngữ" },
  grammar_pattern: { label: "Thanh cấu trúc ngữ pháp", group: "Ngoại ngữ" },
  dialogue_bubbles: { label: "Hội thoại phân vai", group: "Ngoại ngữ" },
  error_correction_pair: { label: "Đối chiếu Sai → Đúng", group: "Ngoại ngữ" },
  objective_list: { label: "Danh sách mục tiêu bài học", group: "Chung" },
  key_takeaways: { label: "Thẻ tóm tắt ghi nhớ", group: "Chung" },
  mini_quiz: { label: "Câu hỏi tự kiểm tra nhanh", group: "Chung" },
};
