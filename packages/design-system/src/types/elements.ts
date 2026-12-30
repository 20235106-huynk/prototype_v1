/**
 * Hợp đồng kiểu dữ liệu cho Design System 3 tầng theo môn học (spec/04 mục 2).
 * Gồm 5 họa tiết nền mờ (`BackgroundMotif`), 19 khối có sẵn và khối cắm từ gói môn (`PackElement`).
 */
import type { PackElement } from "../ports/blocks";
import type { BloomLevel } from "./slide";

export type BackgroundMotif =
  | "none"
  | "blueprint_grid"
  | "terminal_dots"
  | "editorial_lines"
  | "clean_cards";

// ---------------------------------------------------------------------------
// 2.1. Toán – Lý – Hóa – Kỹ thuật (4 khối)
// ---------------------------------------------------------------------------

export type TheoremKind = "theorem" | "definition" | "corollary" | "law" | "lemma";

export interface TheoremBoxElement {
  type: "theorem_box";
  kind: TheoremKind;
  /** Nhãn hiển thị tùy biến (ví dụ "Định lý Pytago"); bỏ trống sẽ suy từ `kind`. */
  label?: string | null;
  title: string;
  hypothesis: string;
  conclusion: string;
  formula_latex?: string | null;
}

export interface FormulaSymbolItem {
  symbol: string;
  meaning: string;
  /** Đơn vị chuẩn SI (ví dụ "N", "kg", "m/s^2"). */
  unit?: string | null;
}

export interface FormulaLegendElement {
  type: "formula_legend";
  formula_latex: string;
  caption?: string | null;
  items: FormulaSymbolItem[];
}

export interface DerivationStep {
  label?: string | null;
  expression: string;
  /** Ghi chú phép biến đổi ngắn ở mũi tên chuyển bước. */
  note?: string | null;
  is_latex?: boolean;
}

export interface StepDerivationElement {
  type: "step_derivation";
  title?: string | null;
  steps: DerivationStep[];
}

export type PitfallSeverity = "warning" | "danger";

export interface PitfallAlertElement {
  type: "pitfall_alert";
  title: string;
  mistake: string;
  fix: string;
  severity?: PitfallSeverity;
}

// ---------------------------------------------------------------------------
// 2.2. CNTT & Lập trình (4 khối)
// ---------------------------------------------------------------------------

export interface CodeSpotlightElement {
  type: "code_spotlight";
  code: string;
  language: string;
  filename?: string | null;
  /** Các số dòng cần tô sáng (1-indexed). */
  highlight_lines?: number[];
  caption?: string | null;
}

export interface IoTraceElement {
  type: "io_trace";
  title?: string | null;
  input_label?: string | null;
  input: string;
  output_label?: string | null;
  output: string;
  note?: string | null;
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
  direction?: "horizontal" | "vertical";
  nodes: FlowDiagramNode[];
  edges?: FlowDiagramEdge[];
}

export interface ComplexityChipsElement {
  type: "complexity_chips";
  time_complexity: string;
  space_complexity: string;
  pros: string[];
  tradeoffs: string[];
}

// ---------------------------------------------------------------------------
// 2.3. Kinh tế – Xã hội – Pháp luật – Quản trị & Ngữ văn – Lịch sử (4 khối)
// ---------------------------------------------------------------------------

export interface StatCardItem {
  value: string;
  label: string;
  detail?: string | null;
  source?: string | null;
}

export interface StatCardsElement {
  type: "stat_cards";
  items: StatCardItem[];
}

export interface TimelineMilestone {
  period: string;
  title: string;
  description?: string | null;
}

export interface TimelineStripElement {
  type: "timeline_strip";
  title?: string | null;
  milestones: TimelineMilestone[];
}

export interface CauseEffectRow {
  left: string;
  right: string;
}

export interface CauseEffectMatrixElement {
  type: "cause_effect_matrix";
  mode?: "cause_effect" | "contrast";
  left_title: string;
  right_title: string;
  rows: CauseEffectRow[];
}

export interface SourceQuoteElement {
  type: "source_quote";
  quote: string;
  attribution?: string | null;
  source_section_id?: string | null;
}

// ---------------------------------------------------------------------------
// 2.4. Ngoại ngữ (4 khối)
// ---------------------------------------------------------------------------

export interface VocabItem {
  term: string;
  part_of_speech?: string | null;
  ipa?: string | null;
  meaning: string;
  example?: string | null;
}

export interface VocabCardElement {
  type: "vocab_card";
  items: VocabItem[];
}

export interface GrammarSlot {
  text: string;
  role?: string | null;
  highlight?: boolean;
}

export interface GrammarPatternElement {
  type: "grammar_pattern";
  title?: string | null;
  slots: GrammarSlot[];
  example?: string | null;
  note?: string | null;
}

export interface DialogueTurn {
  speaker: string;
  side?: "left" | "right";
  text: string;
  translation?: string | null;
}

export interface DialogueBubblesElement {
  type: "dialogue_bubbles";
  context?: string | null;
  turns: DialogueTurn[];
}

export interface ErrorCorrectionItem {
  incorrect: string;
  correct: string;
  explanation?: string | null;
}

export interface ErrorCorrectionPairElement {
  type: "error_correction_pair";
  title?: string | null;
  pairs: ErrorCorrectionItem[];
}

// ---------------------------------------------------------------------------
// 2.5. Sư phạm dùng chung cho mọi môn (3 khối)
// ---------------------------------------------------------------------------

export interface ObjectiveItem {
  text: string;
  bloom_level?: BloomLevel | null;
}

export interface ObjectiveListElement {
  type: "objective_list";
  title?: string | null;
  items: ObjectiveItem[];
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
  /** Chỉ số đáp án đúng trong mảng `options` (0-indexed). */
  correct_index: number;
  explanation?: string | null;
}

// ---------------------------------------------------------------------------
// 19 khối có sẵn, khối của gói môn & Bảng hằng số mô tả
// ---------------------------------------------------------------------------

export type BuiltinSlideElement =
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

export type BuiltinSlideElementType = BuiltinSlideElement["type"];

export type SlideElement = BuiltinSlideElement | PackElement;

export type SlideElementType = SlideElement["type"];

/** Kiểm tra khối có phải khối cắm từ gói môn (tên dạng "<gói>.<khối>") hay không. */
export function isPackElement(element: SlideElement): element is PackElement {
  const dot = element.type.indexOf(".");
  return dot > 0 && dot < element.type.length - 1;
}

/** Kiểm tra tên loại có thuộc 19 khối có sẵn hay không. */
export function isBuiltinElementType(type: string): type is BuiltinSlideElementType {
  return Object.prototype.hasOwnProperty.call(SLIDE_ELEMENT_META, type);
}

export type SlideElementGroup =
  | "stem_math_physics"
  | "computer_science"
  | "humanities_business"
  | "languages"
  | "general";

export interface SlideElementMeta {
  label: string;
  description: string;
  group: SlideElementGroup;
  suggested_packs: string[];
}

export const SLIDE_ELEMENT_META: Record<BuiltinSlideElementType, SlideElementMeta> = {
  theorem_box: {
    label: "Khung Định lý / Định luật",
    description: "Tách rõ giả thiết và kết luận kèm nhãn phân loại định lý, định nghĩa, hệ quả",
    group: "stem_math_physics",
    suggested_packs: ["stem_math_physics"],
  },
  formula_legend: {
    label: "Giải phẫu công thức",
    description: "Công thức KaTeX nổi bật đi kèm thẻ giải nghĩa ký hiệu và đơn vị chuẩn SI",
    group: "stem_math_physics",
    suggested_packs: ["stem_math_physics"],
  },
  step_derivation: {
    label: "Biến đổi từng bước",
    description: "Chuỗi các bước giải mẫu nối tiếp kèm ghi chú phép biến đổi ngắn",
    group: "stem_math_physics",
    suggested_packs: ["stem_math_physics"],
  },
  pitfall_alert: {
    label: "Cảnh báo lỗi thường gặp",
    description: "Nhấn mạnh sai lầm phổ biến (sai dấu, quên đổi đơn vị, thiếu điều kiện) và cách tránh",
    group: "stem_math_physics",
    suggested_packs: ["stem_math_physics", "computer_science"],
  },
  code_spotlight: {
    label: "Mã nguồn tô sáng dòng",
    description: "Khung code kiểu IDE có đánh số dòng và làm nổi bật các dòng trọng tâm",
    group: "computer_science",
    suggested_packs: ["computer_science"],
  },
  io_trace: {
    label: "Đầu vào → Đầu ra (I/O Trace)",
    description: "Cặp thẻ Input và Output giúp minh họa kết quả chạy thử trực quan",
    group: "computer_science",
    suggested_packs: ["computer_science"],
  },
  flow_diagram: {
    label: "Sơ đồ luồng / Kiến trúc",
    description: "Chuỗi 3–5 nút nối mũi tên có nhãn vẽ bằng SVG sắc nét",
    group: "computer_science",
    suggested_packs: ["computer_science", "natural_sciences"],
  },
  complexity_chips: {
    label: "Độ phức tạp & Đánh đổi",
    description: "Nhãn Time/Space Big-O kèm so sánh ưu điểm và đánh đổi kỹ thuật",
    group: "computer_science",
    suggested_packs: ["computer_science"],
  },
  stat_cards: {
    label: "Thẻ số liệu nổi bật",
    description: "Lưới 2–3 con số hoặc mốc trọng tâm cỡ lớn kèm mô tả và nguồn trích dẫn",
    group: "humanities_business",
    suggested_packs: ["humanities_business", "natural_sciences", "literature_history"],
  },
  timeline_strip: {
    label: "Trục thời gian / Giai đoạn",
    description: "Chuỗi 3–5 mốc lịch sử, chu kỳ kinh tế hoặc quy trình quản trị nối tiếp",
    group: "humanities_business",
    suggested_packs: ["humanities_business", "literature_history"],
  },
  cause_effect_matrix: {
    label: "Khung Nhân – Quả / Đối chiếu",
    description: "Hai vế đối xứng trình bày nguyên nhân – hệ quả hoặc hai góc nhìn đối lập",
    group: "humanities_business",
    suggested_packs: ["humanities_business", "natural_sciences", "literature_history"],
  },
  source_quote: {
    label: "Trích dẫn nguyên văn",
    description: "Hộp trích dẫn văn bản, tác phẩm hoặc điều khoản kèm nguồn trong tài liệu",
    group: "humanities_business",
    suggested_packs: ["humanities_business", "literature_history"],
  },
  vocab_card: {
    label: "Thẻ từ vựng & IPA",
    description: "Từ mục tiêu, từ loại, phiên âm quốc tế /IPA/, nghĩa và câu ví dụ",
    group: "languages",
    suggested_packs: ["languages"],
  },
  grammar_pattern: {
    label: "Cấu trúc ngữ pháp",
    description: "Các khối thành phần câu ghép thành công thức ngữ pháp trực quan",
    group: "languages",
    suggested_packs: ["languages"],
  },
  dialogue_bubbles: {
    label: "Hội thoại phân vai",
    description: "Bong bóng lời thoại 2 nhân vật A – B minh họa ngữ cảnh giao tiếp",
    group: "languages",
    suggested_packs: ["languages"],
  },
  error_correction_pair: {
    label: "Đối chiếu Sai ✗ → Đúng ✓",
    description: "Đặt câu sai phổ biến cạnh câu diễn đạt đúng kèm giải thích ngắn",
    group: "languages",
    suggested_packs: ["languages"],
  },
  objective_list: {
    label: "Mục tiêu bài học (Bloom)",
    description: "Danh sách mục tiêu cần đạt đầu bài gắn với bậc nhận thức Bloom",
    group: "general",
    suggested_packs: ["general"],
  },
  key_takeaways: {
    label: "Tóm tắt ghi nhớ",
    description: "Các ý chốt cuối chương kèm dấu tích kiểm tra",
    group: "general",
    suggested_packs: ["general"],
  },
  mini_quiz: {
    label: "Câu hỏi tự kiểm tra nhanh",
    description: "Trắc nghiệm 3–4 đáp án kèm đáp án đúng và giải thích ngắn",
    group: "general",
    suggested_packs: ["general"],
  },
};
