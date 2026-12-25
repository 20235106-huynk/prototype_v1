/**
 * Khối thành phần chuyên môn đặt trong slide (spec/04 mục 2), phân biệt bằng trường "type".
 * Bản Python ở apps/api/app/media/slide_spec.py phải dùng đúng các tên trường này.
 *
 * Quy ước công thức (spec/04 mục 2):
 * - Trường chỉ chứa công thức (formula_latex, symbol_latex): LaTeX thuần, không có dấu $.
 * - Câu chữ có ghi "xen công thức" ở dưới: công thức đặt giữa $...$, dấu đô la thật viết \$.
 * - Mọi trường còn lại là chữ thường, không đọc $.
 */
import type { BloomLevel } from "./slide";

export type BackgroundMotif =
  | "none"
  | "blueprint_grid"
  | "terminal_dots"
  | "editorial_lines"
  | "clean_cards";

interface ElementBase<Type extends string> {
  type: Type;
  /** Tiêu đề riêng của khối. */
  title?: string | null;
}

// Toán, Lý, Hóa, Kỹ thuật

export interface TheoremBoxElement extends ElementBase<"theorem_box"> {
  variant: "theorem" | "law" | "definition" | "corollary";
  /** Câu chữ xen công thức $...$. */
  hypothesis?: string | null;
  /** Câu chữ xen công thức $...$. */
  conclusion: string;
}

export interface FormulaLegendElement extends ElementBase<"formula_legend"> {
  /** LaTeX thuần, không có $. */
  formula_latex: string;
  /** symbol_latex là LaTeX thuần; meaning xen công thức $...$; unit là chữ thường, ví dụ "m/s^2". */
  quantities: { symbol_latex: string; meaning: string; unit?: string | null }[];
}

export interface StepDerivationElement extends ElementBase<"step_derivation"> {
  /** note là phép biến đổi dẫn tới bước này. Cả content và note xen công thức $...$. */
  steps: { content: string; note?: string | null }[];
}

export interface PitfallAlertElement extends ElementBase<"pitfall_alert"> {
  /** Câu chữ xen công thức $...$. */
  message: string;
}

// Công nghệ thông tin

export interface CodeSpotlightElement extends ElementBase<"code_spotlight"> {
  code: string;
  language?: string | null;
  filename?: string | null;
  /** Số thứ tự dòng, tính từ 1. */
  highlight_lines?: number[];
}

export interface IoTraceElement extends ElementBase<"io_trace"> {
  input: string;
  output: string;
}

export interface FlowDiagramElement extends ElementBase<"flow_diagram"> {
  /** 3 đến 5 nút theo thứ tự; edge_label ghi trên mũi tên đi ra từ nút đó. */
  nodes: { label: string; edge_label?: string | null }[];
  /** Sơ đồ chu trình: nút cuối nối về nút đầu. */
  is_cycle?: boolean;
}

export interface ComplexityChipsElement extends ElementBase<"complexity_chips"> {
  time_complexity?: string | null;
  space_complexity?: string | null;
  advantages?: string[];
  trade_offs?: string[];
}

// Kinh tế, Xã hội, Pháp luật, Lịch sử

export interface StatCardsElement extends ElementBase<"stat_cards"> {
  /** 2 đến 3 thẻ. */
  cards: { value: string; description: string; source_section_id?: string | null }[];
}

export interface TimelineStripElement extends ElementBase<"timeline_strip"> {
  milestones: { time: string; description: string }[];
}

export interface CauseEffectMatrixElement extends ElementBase<"cause_effect_matrix"> {
  /** cause_effect: trái dẫn tới phải. comparison: hai góc nhìn đối chiếu. */
  relation: "cause_effect" | "comparison";
  left: { heading: string; items: string[] };
  right: { heading: string; items: string[] };
}

export interface SourceQuoteElement extends ElementBase<"source_quote"> {
  quote: string;
  attribution?: string | null;
  source_section_id?: string | null;
}

// Ngoại ngữ

export interface VocabCardElement extends ElementBase<"vocab_card"> {
  word: string;
  part_of_speech?: string | null;
  ipa?: string | null;
  meaning: string;
  /** Câu ví dụ; từ khóa cần in đậm đặt giữa hai cặp dấu **. */
  example?: string | null;
}

export interface GrammarPatternElement extends ElementBase<"grammar_pattern"> {
  /** role là vai trò ngữ pháp, ví dụ "Chủ ngữ". */
  parts: { text: string; role?: string | null }[];
}

export interface DialogueBubblesElement extends ElementBase<"dialogue_bubbles"> {
  turns: { speaker: "A" | "B"; name?: string | null; text: string }[];
}

export interface ErrorCorrectionPairElement extends ElementBase<"error_correction_pair"> {
  incorrect: string;
  correct: string;
  /** Đoạn sai cần gạch ngang, chép đúng như trong incorrect. */
  incorrect_part?: string | null;
  /** Đoạn đã sửa cần tô xanh, chép đúng như trong correct. */
  correct_part?: string | null;
}

// Dùng chung cho mọi môn

export interface ObjectiveListElement extends ElementBase<"objective_list"> {
  /** text xen công thức $...$. */
  objectives: { text: string; bloom_level?: BloomLevel | null }[];
}

export interface KeyTakeawaysElement extends ElementBase<"key_takeaways"> {
  /** Mỗi ý xen công thức $...$. */
  items: string[];
}

export interface MiniQuizElement extends ElementBase<"mini_quiz"> {
  /** Câu chữ xen công thức $...$. */
  question: string;
  /** 3 đến 4 đáp án, xen công thức $...$. */
  options: string[];
  /** Vị trí đáp án đúng trong options, tính từ 0. */
  correct_index: number;
  /** Câu chữ xen công thức $...$. */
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

/** subject_packs là mã các gói môn nên dùng khối; "general" nghĩa là môn nào cũng dùng được. */
export const SLIDE_ELEMENT_META: Record<
  SlideElementType,
  { label: string; subject_packs: string[] }
> = {
  theorem_box: { label: "Khung định lý", subject_packs: ["stem_math_physics"] },
  formula_legend: { label: "Giải nghĩa công thức", subject_packs: ["stem_math_physics"] },
  step_derivation: { label: "Biến đổi từng bước", subject_packs: ["stem_math_physics"] },
  pitfall_alert: { label: "Lỗi thường gặp", subject_packs: ["stem_math_physics"] },
  code_spotlight: { label: "Đoạn mã trọng tâm", subject_packs: ["computer_science"] },
  io_trace: { label: "Đầu vào, đầu ra", subject_packs: ["computer_science"] },
  flow_diagram: {
    label: "Sơ đồ luồng",
    subject_packs: ["computer_science", "natural_sciences"],
  },
  complexity_chips: {
    label: "Độ phức tạp và đánh đổi",
    subject_packs: ["computer_science"],
  },
  stat_cards: {
    label: "Thẻ số liệu",
    subject_packs: ["humanities_business", "literature_history", "natural_sciences"],
  },
  timeline_strip: {
    label: "Trục thời gian",
    subject_packs: ["humanities_business", "literature_history"],
  },
  cause_effect_matrix: {
    label: "Nhân quả, đối chiếu",
    subject_packs: ["humanities_business", "literature_history", "natural_sciences"],
  },
  source_quote: {
    label: "Trích dẫn nguyên văn",
    subject_packs: ["humanities_business", "literature_history"],
  },
  vocab_card: { label: "Thẻ từ vựng", subject_packs: ["languages"] },
  grammar_pattern: { label: "Cấu trúc câu", subject_packs: ["languages"] },
  dialogue_bubbles: { label: "Hội thoại", subject_packs: ["languages"] },
  error_correction_pair: { label: "Câu sai, câu đúng", subject_packs: ["languages"] },
  objective_list: { label: "Mục tiêu bài học", subject_packs: ["general"] },
  key_takeaways: { label: "Ghi nhớ", subject_packs: ["general"] },
  mini_quiz: { label: "Câu hỏi nhanh", subject_packs: ["general"] },
};
