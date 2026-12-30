/**
 * Bảng mô tả ô nhập và hàm thuần cho 19 loại khối chuyên môn.
 * Không phụ thuộc React hay giá trị runtime từ @lecture/design-system để Node test chạy thẳng.
 */
import type {
  BlockProblem,
  BuiltinSlideElement,
  BuiltinSlideElementType,
  FlowDiagramElement,
  FlowDiagramNode,
  MiniQuizElement,
  PackElement,
  SlideDeckSpec,
  SlideElement,
  SlideElementType,
  SlideLayout,
} from "@lecture/design-system";

export const MAX_SLIDE_ELEMENTS = 6;

const LABEL_MAX = 160;
const SENTENCE_MAX = 600;
const QUOTE_MAX = 1200;
const CODE_MAX = 4000;
const LANGUAGE_MAX = 32;
const HIGHLIGHT_LINES_MAX = 50;

/** Bố cục không vẽ khối chuyên môn; khớp với slide_spec.py và element-fit.ts. */
export const HIDDEN_ELEMENT_LAYOUTS: ReadonlySet<SlideLayout> = new Set([
  "title",
  "two_column",
  "visual_focus",
]);

export type ElementFieldKind =
  | "text"
  | "long"
  | "code"
  | "choice"
  | "toggle"
  | "numbers"
  | "node"
  | "index";

export interface FieldOption {
  value: string;
  label: string;
}

export interface ElementField {
  path: string;
  label: string;
  kind: ElementFieldKind;
  required?: boolean;
  /** Trường máy chủ đòi phải có kiểu chuỗi nhưng cho phép để trống (""). */
  allowEmpty?: boolean;
  max?: number;
  options?: readonly FieldOption[];
  placeholder?: string;
}

export interface ElementList {
  path: string;
  label: string;
  itemLabel: string;
  /** Đánh chữ cái A, B, C... thay vì số 1, 2, 3... */
  lettered?: boolean;
  min: number;
  max: number;
  fields: readonly ElementField[];
  createItem: (element: SlideElement) => unknown;
}

export interface ElementFormSpec {
  fields: readonly ElementField[];
  lists: readonly ElementList[];
}

export interface ElementProblem {
  index: number;
  path: string;
  message: string;
}

const THEOREM_KIND_OPTIONS: readonly FieldOption[] = [
  { value: "theorem", label: "Định lý" },
  { value: "definition", label: "Định nghĩa" },
  { value: "corollary", label: "Hệ quả" },
  { value: "law", label: "Định luật" },
  { value: "lemma", label: "Bổ đề" },
];

const SEVERITY_OPTIONS: readonly FieldOption[] = [
  { value: "warning", label: "Cảnh báo" },
  { value: "danger", label: "Lỗi nghiêm trọng" },
];

const DIRECTION_OPTIONS: readonly FieldOption[] = [
  { value: "horizontal", label: "Ngang" },
  { value: "vertical", label: "Dọc" },
];

const MATRIX_MODE_OPTIONS: readonly FieldOption[] = [
  { value: "cause_effect", label: "Nguyên nhân – Hệ quả" },
  { value: "contrast", label: "Đối chiếu hai vế" },
];

const SIDE_OPTIONS: readonly FieldOption[] = [
  { value: "", label: "Tự động" },
  { value: "left", label: "Bên trái" },
  { value: "right", label: "Bên phải" },
];

const BLOOM_OPTIONS: readonly FieldOption[] = [
  { value: "", label: "Không chọn" },
  { value: "remember", label: "Nhận biết" },
  { value: "understand", label: "Thông hiểu" },
  { value: "apply", label: "Vận dụng" },
  { value: "analyze", label: "Phân tích" },
  { value: "evaluate", label: "Đánh giá" },
  { value: "create", label: "Sáng tạo" },
];

function nextNodeId(nodes: readonly FlowDiagramNode[]): string {
  const used = new Set(nodes.map((n) => n.id));
  let n = nodes.length + 1;
  while (used.has(`n${n}`)) n += 1;
  return `n${n}`;
}

export const ELEMENT_FORMS: Record<BuiltinSlideElementType, ElementFormSpec> = {
  theorem_box: {
    fields: [
      { path: "kind", label: "Loại", kind: "choice", required: true, options: THEOREM_KIND_OPTIONS },
      { path: "label", label: "Nhãn riêng", kind: "text", max: LABEL_MAX },
      { path: "title", label: "Tên", kind: "text", required: true, max: LABEL_MAX },
      {
        path: "hypothesis",
        label: "Giả thiết",
        kind: "long",
        allowEmpty: true,
        max: SENTENCE_MAX,
      },
      { path: "conclusion", label: "Kết luận", kind: "long", required: true, max: SENTENCE_MAX },
      { path: "formula_latex", label: "Công thức LaTeX", kind: "text", max: SENTENCE_MAX },
    ],
    lists: [],
  },

  formula_legend: {
    fields: [
      {
        path: "formula_latex",
        label: "Công thức LaTeX",
        kind: "text",
        required: true,
        max: SENTENCE_MAX,
      },
      { path: "caption", label: "Chú thích", kind: "text", max: SENTENCE_MAX },
    ],
    lists: [
      {
        path: "items",
        label: "Ký hiệu trong công thức",
        itemLabel: "Ký hiệu",
        min: 1,
        max: 8,
        fields: [
          { path: "symbol", label: "Ký hiệu", kind: "text", required: true, max: LABEL_MAX },
          { path: "meaning", label: "Ý nghĩa", kind: "text", required: true, max: SENTENCE_MAX },
          { path: "unit", label: "Đơn vị", kind: "text", max: LABEL_MAX },
        ],
        createItem: () => ({ symbol: "x", meaning: "Biến số", unit: null }),
      },
    ],
  },

  step_derivation: {
    fields: [{ path: "title", label: "Tiêu đề", kind: "text", max: LABEL_MAX }],
    lists: [
      {
        path: "steps",
        label: "Các bước biến đổi",
        itemLabel: "Bước",
        min: 1,
        max: 8,
        fields: [
          { path: "label", label: "Tên bước", kind: "text", max: LABEL_MAX },
          {
            path: "expression",
            label: "Biểu thức",
            kind: "text",
            required: true,
            max: SENTENCE_MAX,
          },
          { path: "note", label: "Ghi chú", kind: "text", max: SENTENCE_MAX },
          { path: "is_latex", label: "Viết theo kiểu LaTeX", kind: "toggle" },
        ],
        createItem: () => ({ label: null, expression: "a = b", note: null, is_latex: false }),
      },
    ],
  },

  pitfall_alert: {
    fields: [
      { path: "title", label: "Tiêu đề", kind: "text", required: true, max: LABEL_MAX },
      { path: "mistake", label: "Lỗi thường gặp", kind: "long", required: true, max: SENTENCE_MAX },
      { path: "fix", label: "Cách khắc phục", kind: "long", required: true, max: SENTENCE_MAX },
      {
        path: "severity",
        label: "Mức độ",
        kind: "choice",
        required: true,
        options: SEVERITY_OPTIONS,
      },
    ],
    lists: [],
  },

  code_spotlight: {
    fields: [
      { path: "code", label: "Mã nguồn", kind: "code", required: true, max: CODE_MAX },
      {
        path: "language",
        label: "Ngôn ngữ",
        kind: "text",
        allowEmpty: true,
        max: LANGUAGE_MAX,
        placeholder: "python",
      },
      { path: "filename", label: "Tên tệp", kind: "text", max: LABEL_MAX },
      {
        path: "highlight_lines",
        label: "Dòng tô sáng",
        kind: "numbers",
        placeholder: "2, 4-6",
      },
      { path: "caption", label: "Chú thích", kind: "text", max: SENTENCE_MAX },
    ],
    lists: [],
  },

  io_trace: {
    fields: [
      { path: "title", label: "Tiêu đề", kind: "text", max: LABEL_MAX },
      { path: "input_label", label: "Nhãn đầu vào", kind: "text", max: LABEL_MAX },
      { path: "input", label: "Đầu vào", kind: "code", allowEmpty: true, max: CODE_MAX },
      { path: "output_label", label: "Nhãn đầu ra", kind: "text", max: LABEL_MAX },
      { path: "output", label: "Đầu ra", kind: "code", allowEmpty: true, max: CODE_MAX },
      { path: "note", label: "Ghi chú", kind: "long", max: SENTENCE_MAX },
    ],
    lists: [],
  },

  flow_diagram: {
    fields: [
      { path: "title", label: "Tiêu đề", kind: "text", max: LABEL_MAX },
      {
        path: "direction",
        label: "Hướng sơ đồ",
        kind: "choice",
        required: true,
        options: DIRECTION_OPTIONS,
      },
    ],
    lists: [
      {
        path: "nodes",
        label: "Các nút",
        itemLabel: "Nút",
        min: 3,
        max: 5,
        fields: [
          { path: "label", label: "Tên nút", kind: "text", required: true, max: LABEL_MAX },
          { path: "sublabel", label: "Mô tả phụ", kind: "text", max: LABEL_MAX },
        ],
        createItem: (element) => {
          const nodes = (element as FlowDiagramElement).nodes ?? [];
          return {
            id: nextNodeId(nodes),
            label: `Bước ${nodes.length + 1}`,
            sublabel: null,
          };
        },
      },
      {
        path: "edges",
        label: "Các mũi tên",
        itemLabel: "Mũi tên",
        min: 0,
        max: 10,
        fields: [
          { path: "from", label: "Từ nút", kind: "node", required: true, max: LABEL_MAX },
          { path: "to", label: "Đến nút", kind: "node", required: true, max: LABEL_MAX },
          { path: "label", label: "Nhãn mũi tên", kind: "text", max: LABEL_MAX },
        ],
        createItem: (element) => {
          const nodes = (element as FlowDiagramElement).nodes ?? [];
          const from = nodes[0]?.id ?? "";
          const to = nodes[1]?.id ?? from;
          return { from, to, label: null };
        },
      },
    ],
  },

  complexity_chips: {
    fields: [
      {
        path: "time_complexity",
        label: "Độ phức tạp thời gian",
        kind: "text",
        required: true,
        max: LABEL_MAX,
      },
      {
        path: "space_complexity",
        label: "Độ phức tạp bộ nhớ",
        kind: "text",
        required: true,
        max: LABEL_MAX,
      },
    ],
    lists: [
      {
        path: "pros",
        label: "Ưu điểm",
        itemLabel: "Ưu điểm",
        min: 0,
        max: 6,
        fields: [{ path: "", label: "Ưu điểm", kind: "text", required: true, max: SENTENCE_MAX }],
        createItem: () => "Ưu điểm mới",
      },
      {
        path: "tradeoffs",
        label: "Đánh đổi",
        itemLabel: "Đánh đổi",
        min: 0,
        max: 6,
        fields: [{ path: "", label: "Đánh đổi", kind: "text", required: true, max: SENTENCE_MAX }],
        createItem: () => "Đánh đổi mới",
      },
    ],
  },

  stat_cards: {
    fields: [],
    lists: [
      {
        path: "items",
        label: "Các thẻ số liệu",
        itemLabel: "Thẻ",
        min: 2,
        max: 3,
        fields: [
          { path: "value", label: "Số liệu", kind: "text", required: true, max: LABEL_MAX },
          { path: "label", label: "Nhãn", kind: "text", required: true, max: LABEL_MAX },
          { path: "detail", label: "Chi tiết", kind: "text", max: SENTENCE_MAX },
          { path: "source", label: "Nguồn", kind: "text", max: LABEL_MAX },
        ],
        createItem: () => ({ value: "100%", label: "Chỉ số", detail: null, source: null }),
      },
    ],
  },

  timeline_strip: {
    fields: [{ path: "title", label: "Tiêu đề", kind: "text", max: LABEL_MAX }],
    lists: [
      {
        path: "milestones",
        label: "Các mốc thời gian",
        itemLabel: "Mốc",
        min: 1,
        max: 8,
        fields: [
          { path: "period", label: "Thời điểm", kind: "text", required: true, max: LABEL_MAX },
          { path: "title", label: "Tên mốc", kind: "text", required: true, max: LABEL_MAX },
          { path: "description", label: "Mô tả", kind: "long", max: SENTENCE_MAX },
        ],
        createItem: () => ({ period: "Giai đoạn mới", title: "Sự kiện chính", description: null }),
      },
    ],
  },

  cause_effect_matrix: {
    fields: [
      {
        path: "mode",
        label: "Kiểu bảng",
        kind: "choice",
        required: true,
        options: MATRIX_MODE_OPTIONS,
      },
      {
        path: "left_title",
        label: "Tiêu đề cột trái",
        kind: "text",
        required: true,
        max: LABEL_MAX,
      },
      {
        path: "right_title",
        label: "Tiêu đề cột phải",
        kind: "text",
        required: true,
        max: LABEL_MAX,
      },
    ],
    lists: [
      {
        path: "rows",
        label: "Các cặp đối chiếu",
        itemLabel: "Dòng",
        min: 1,
        max: 6,
        fields: [
          { path: "left", label: "Vế trái", kind: "long", required: true, max: SENTENCE_MAX },
          { path: "right", label: "Vế phải", kind: "long", required: true, max: SENTENCE_MAX },
        ],
        createItem: () => ({ left: "Nội dung vế trái", right: "Nội dung vế phải" }),
      },
    ],
  },

  source_quote: {
    fields: [
      { path: "quote", label: "Trích dẫn", kind: "long", required: true, max: QUOTE_MAX },
      { path: "attribution", label: "Tác giả / Nguồn", kind: "text", max: LABEL_MAX },
    ],
    lists: [],
  },

  vocab_card: {
    fields: [],
    lists: [
      {
        path: "items",
        label: "Danh sách từ vựng",
        itemLabel: "Từ",
        min: 1,
        max: 8,
        fields: [
          { path: "term", label: "Từ vựng", kind: "text", required: true, max: LABEL_MAX },
          { path: "part_of_speech", label: "Từ loại", kind: "text", max: LABEL_MAX },
          { path: "ipa", label: "Phiên âm IPA", kind: "text", max: LABEL_MAX },
          { path: "meaning", label: "Nghĩa", kind: "text", required: true, max: SENTENCE_MAX },
          { path: "example", label: "Câu ví dụ", kind: "long", max: SENTENCE_MAX },
        ],
        createItem: () => ({
          term: "example",
          part_of_speech: null,
          ipa: null,
          meaning: "Ví dụ",
          example: null,
        }),
      },
    ],
  },

  grammar_pattern: {
    fields: [
      { path: "title", label: "Tiêu đề", kind: "text", max: LABEL_MAX },
      { path: "example", label: "Câu ví dụ", kind: "long", max: SENTENCE_MAX },
      { path: "note", label: "Ghi chú", kind: "long", max: SENTENCE_MAX },
    ],
    lists: [
      {
        path: "slots",
        label: "Các thành phần câu",
        itemLabel: "Thành phần",
        min: 1,
        max: 8,
        fields: [
          { path: "text", label: "Nội dung", kind: "text", required: true, max: LABEL_MAX },
          { path: "role", label: "Vai trò", kind: "text", max: LABEL_MAX },
          { path: "highlight", label: "Tô nổi bật", kind: "toggle" },
        ],
        createItem: () => ({ text: "S", role: "Chủ ngữ", highlight: false }),
      },
    ],
  },

  dialogue_bubbles: {
    fields: [{ path: "context", label: "Ngữ cảnh", kind: "text", max: SENTENCE_MAX }],
    lists: [
      {
        path: "turns",
        label: "Các lượt thoại",
        itemLabel: "Lượt",
        min: 1,
        max: 8,
        fields: [
          { path: "speaker", label: "Người nói", kind: "text", required: true, max: LABEL_MAX },
          { path: "side", label: "Vị trí", kind: "choice", options: SIDE_OPTIONS },
          { path: "text", label: "Lời thoại", kind: "long", required: true, max: SENTENCE_MAX },
          { path: "translation", label: "Dịch nghĩa", kind: "text", max: SENTENCE_MAX },
        ],
        createItem: () => ({
          speaker: "A",
          text: "Xin chào!",
          translation: null,
        }),
      },
    ],
  },

  error_correction_pair: {
    fields: [{ path: "title", label: "Tiêu đề", kind: "text", max: LABEL_MAX }],
    lists: [
      {
        path: "pairs",
        label: "Các cặp Sai – Đúng",
        itemLabel: "Cặp",
        min: 1,
        max: 6,
        fields: [
          { path: "incorrect", label: "Câu sai", kind: "text", required: true, max: SENTENCE_MAX },
          { path: "correct", label: "Câu đúng", kind: "text", required: true, max: SENTENCE_MAX },
          { path: "explanation", label: "Giải thích", kind: "long", max: SENTENCE_MAX },
        ],
        createItem: () => ({
          incorrect: "Câu diễn đạt sai",
          correct: "Câu diễn đạt đúng",
          explanation: null,
        }),
      },
    ],
  },

  objective_list: {
    fields: [{ path: "title", label: "Tiêu đề", kind: "text", max: LABEL_MAX }],
    lists: [
      {
        path: "items",
        label: "Danh sách mục tiêu",
        itemLabel: "Mục tiêu",
        min: 1,
        max: 8,
        fields: [
          { path: "text", label: "Nội dung", kind: "text", required: true, max: SENTENCE_MAX },
          { path: "bloom_level", label: "Mức nhận thức", kind: "choice", options: BLOOM_OPTIONS },
        ],
        createItem: () => ({ text: "Trình bày được nội dung chính", bloom_level: null }),
      },
    ],
  },

  key_takeaways: {
    fields: [{ path: "title", label: "Tiêu đề", kind: "text", max: LABEL_MAX }],
    lists: [
      {
        path: "items",
        label: "Các ý cần nhớ",
        itemLabel: "Ý",
        min: 1,
        max: 8,
        fields: [{ path: "", label: "Ý", kind: "text", required: true, max: SENTENCE_MAX }],
        createItem: () => "Ý chính cần ghi nhớ",
      },
    ],
  },

  mini_quiz: {
    fields: [
      { path: "question", label: "Câu hỏi", kind: "long", required: true, max: SENTENCE_MAX },
      { path: "correct_index", label: "Đáp án đúng", kind: "index", required: true },
      { path: "explanation", label: "Giải thích", kind: "long", max: SENTENCE_MAX },
    ],
    lists: [
      {
        path: "options",
        label: "Các đáp án",
        itemLabel: "Đáp án",
        lettered: true,
        min: 3,
        max: 4,
        fields: [{ path: "", label: "Đáp án", kind: "text", required: true, max: SENTENCE_MAX }],
        createItem: (element) => {
          const count = (element as MiniQuizElement).options?.length ?? 0;
          return `Đáp án ${String.fromCharCode(65 + count)}`;
        },
      },
    ],
  },
};

/** Tên hiển thị của mục thứ `index` trong danh sách ("Ý 1", "Đáp án A"...). */
export function itemTitle(list: ElementList, index: number): string {
  const suffix = list.lettered ? String.fromCharCode(65 + index) : String(index + 1);
  return `${list.itemLabel} ${suffix}`;
}

export function newElement(type: BuiltinSlideElementType): BuiltinSlideElement {
  switch (type) {
    case "theorem_box":
      return {
        type: "theorem_box",
        kind: "theorem",
        label: null,
        title: "Định lý mới",
        hypothesis: "Cho giả thiết ban đầu",
        conclusion: "Suy ra kết luận",
        formula_latex: null,
      };
    case "formula_legend":
      return {
        type: "formula_legend",
        formula_latex: "F = m \\cdot a",
        caption: null,
        items: [{ symbol: "F", meaning: "Lực tác dụng", unit: "N" }],
      };
    case "step_derivation":
      return {
        type: "step_derivation",
        title: null,
        steps: [{ label: "Bước 1", expression: "x + 1 = 2", note: null, is_latex: false }],
      };
    case "pitfall_alert":
      return {
        type: "pitfall_alert",
        title: "Lưu ý dễ nhầm",
        mistake: "Lỗi học sinh hay mắc phải",
        fix: "Cách làm đúng để tránh nhầm",
        severity: "warning",
      };
    case "code_spotlight":
      return {
        type: "code_spotlight",
        code: "print('Xin chao')",
        language: "python",
        filename: null,
        highlight_lines: [],
        caption: null,
      };
    case "io_trace":
      return {
        type: "io_trace",
        title: null,
        input_label: null,
        input: "n = 5",
        output_label: null,
        output: "120",
        note: null,
      };
    case "flow_diagram":
      return {
        type: "flow_diagram",
        title: null,
        direction: "horizontal",
        nodes: [
          { id: "n1", label: "Đầu vào", sublabel: null },
          { id: "n2", label: "Xử lý", sublabel: null },
          { id: "n3", label: "Kết quả", sublabel: null },
        ],
        edges: [
          { from: "n1", to: "n2", label: null },
          { from: "n2", to: "n3", label: null },
        ],
      };
    case "complexity_chips":
      return {
        type: "complexity_chips",
        time_complexity: "O(n)",
        space_complexity: "O(1)",
        pros: ["Dễ cài đặt"],
        tradeoffs: [],
      };
    case "stat_cards":
      return {
        type: "stat_cards",
        items: [
          { value: "75%", label: "Chỉ số 1", detail: null, source: null },
          { value: "25%", label: "Chỉ số 2", detail: null, source: null },
        ],
      };
    case "timeline_strip":
      return {
        type: "timeline_strip",
        title: null,
        milestones: [{ period: "Giai đoạn 1", title: "Mốc khởi đầu", description: null }],
      };
    case "cause_effect_matrix":
      return {
        type: "cause_effect_matrix",
        mode: "cause_effect",
        left_title: "Nguyên nhân",
        right_title: "Hệ quả",
        rows: [{ left: "Nguyên nhân chính", right: "Hệ quả tương ứng" }],
      };
    case "source_quote":
      return {
        type: "source_quote",
        quote: "Nội dung trích dẫn tiêu biểu.",
        attribution: null,
      };
    case "vocab_card":
      return {
        type: "vocab_card",
        items: [
          {
            term: "concept",
            part_of_speech: "n.",
            ipa: "/ˈkɒn.sept/",
            meaning: "Khái niệm",
            example: null,
          },
        ],
      };
    case "grammar_pattern":
      return {
        type: "grammar_pattern",
        title: null,
        slots: [
          { text: "S", role: "Chủ ngữ", highlight: false },
          { text: "V", role: "Động từ", highlight: true },
        ],
        example: null,
        note: null,
      };
    case "dialogue_bubbles":
      return {
        type: "dialogue_bubbles",
        context: null,
        turns: [{ speaker: "A", side: "left", text: "Hello! How are you?", translation: null }],
      };
    case "error_correction_pair":
      return {
        type: "error_correction_pair",
        title: null,
        pairs: [
          {
            incorrect: "He go to school.",
            correct: "He goes to school.",
            explanation: null,
          },
        ],
      };
    case "objective_list":
      return {
        type: "objective_list",
        title: null,
        items: [{ text: "Nắm được kiến thức trọng tâm của bài", bloom_level: "understand" }],
      };
    case "key_takeaways":
      return {
        type: "key_takeaways",
        title: null,
        items: ["Ý chính cần ghi nhớ"],
      };
    case "mini_quiz":
      return {
        type: "mini_quiz",
        question: "Câu hỏi kiểm tra nhanh?",
        options: ["Đáp án A", "Đáp án B", "Đáp án C"],
        correct_index: 0,
        explanation: null,
      };
  }
}

export function findFieldSpec(
  form: ElementFormSpec,
  parts: readonly string[]
): ElementField | undefined {
  if (parts.length === 1) {
    return form.fields.find((f) => f.path === parts[0]);
  }
  const list = form.lists.find((l) => l.path === parts[0]);
  if (!list) return undefined;
  if (parts.length === 2) {
    return list.fields.find((f) => f.path === "");
  }
  if (parts.length === 3) {
    return list.fields.find((f) => f.path === parts[2]);
  }
  return undefined;
}

function normalizeValue(field: ElementField | undefined, value: unknown): unknown {
  if (!field) return value;
  if (field.kind === "toggle") return Boolean(value);
  if (field.kind === "index") return typeof value === "number" ? value : Number(value);
  if (field.kind === "numbers") return Array.isArray(value) ? value : [];
  if (typeof value === "string") {
    if (!field.required && !field.allowEmpty && value === "") {
      return null;
    }
    return value;
  }
  return value;
}

/** Trả bảng ô nhập của khối có sẵn; khối của gói môn trả undefined. */
export function formForElement(element: SlideElement): ElementFormSpec | undefined {
  if (!Object.prototype.hasOwnProperty.call(ELEMENT_FORMS, element.type)) {
    return undefined;
  }
  return ELEMENT_FORMS[element.type as BuiltinSlideElementType];
}

export function setField<T extends SlideElement>(
  element: T,
  path: string,
  value: unknown
): T {
  const form = formForElement(element);
  if (!form) return element;
  const parts = path.split(".");
  const field = findFieldSpec(form, parts);
  const nextVal = normalizeValue(field, value);
  const record = element as unknown as Record<string, unknown>;

  if (parts.length === 1) {
    return { ...element, [parts[0]]: nextVal };
  }

  const [listPath, idxStr, subPath] = parts;
  const idx = Number(idxStr);
  const rawList = Array.isArray(record[listPath]) ? (record[listPath] as unknown[]) : [];
  if (!Number.isInteger(idx) || idx < 0 || idx >= rawList.length) {
    return element;
  }

  const nextList = rawList.map((item, i) => {
    if (i !== idx) return item;
    if (parts.length === 2) return nextVal;
    const obj = (item && typeof item === "object" ? item : {}) as Record<string, unknown>;
    return { ...obj, [subPath]: nextVal };
  });

  return { ...element, [listPath]: nextList };
}

export function addItem<T extends SlideElement>(element: T, listPath: string): T {
  const form = formForElement(element);
  if (!form) return element;
  const list = form.lists.find((l) => l.path === listPath);
  if (!list) return element;
  const record = element as unknown as Record<string, unknown>;
  const current = Array.isArray(record[listPath]) ? (record[listPath] as unknown[]) : [];
  if (current.length >= list.max) return element;
  return {
    ...element,
    [listPath]: [...current, list.createItem(element)],
  };
}

export function removeItem<T extends SlideElement>(
  element: T,
  listPath: string,
  index: number
): T {
  const form = formForElement(element);
  if (!form) return element;
  const list = form.lists.find((l) => l.path === listPath);
  if (!list) return element;
  const record = element as unknown as Record<string, unknown>;
  const current = Array.isArray(record[listPath]) ? (record[listPath] as unknown[]) : [];
  if (current.length <= list.min || index < 0 || index >= current.length) {
    return element;
  }

  const nextList = current.filter((_, i) => i !== index);
  const next: Record<string, unknown> = { ...record, [listPath]: nextList };

  if (element.type === "mini_quiz" && listPath === "options") {
    const oldCorrect = element.correct_index;
    if (index < oldCorrect) {
      next.correct_index = oldCorrect - 1;
    } else if (index === oldCorrect) {
      next.correct_index = Math.min(oldCorrect, nextList.length - 1);
    }
  } else if (element.type === "flow_diagram" && listPath === "nodes") {
    const removed = current[index] as FlowDiagramNode | undefined;
    if (removed) {
      const edges = element.edges ?? [];
      next.edges = edges.filter((e) => e.from !== removed.id && e.to !== removed.id);
    }
  }

  return next as unknown as T;
}

function validateFieldValue(
  field: ElementField,
  label: string,
  value: unknown,
  element: SlideElement
): string | null {
  if (field.kind === "toggle") return null;

  if (field.kind === "numbers") {
    if (value === undefined || value === null) return null;
    if (!Array.isArray(value)) return `Ô ${label} không hợp lệ.`;
    if (value.length > HIGHLIGHT_LINES_MAX) {
      return `Ô ${label} tối đa ${HIGHLIGHT_LINES_MAX} dòng.`;
    }
    if (value.some((n) => !Number.isInteger(n) || (n as number) < 1)) {
      return `Ô ${label} chỉ nhận số dòng từ 1 trở lên.`;
    }
    return null;
  }

  if (field.kind === "index") {
    const options = (element as MiniQuizElement).options ?? [];
    if (typeof value !== "number" || !Number.isInteger(value) || value < 0 || value >= options.length) {
      return `Ô ${label} không khớp danh sách đáp án.`;
    }
    return null;
  }

  if (field.kind === "node") {
    const text = typeof value === "string" ? value.trim() : "";
    if (!text) return `Ô ${label} đang trống.`;
    const nodes = (element as FlowDiagramElement).nodes ?? [];
    if (!nodes.some((n) => n.id === text)) {
      return `Ô ${label} phải chọn một nút trong sơ đồ.`;
    }
    return null;
  }

  const text = typeof value === "string" ? value : "";
  const trimmed = text.trim();
  if (field.required && trimmed.length === 0) {
    return `Ô ${label} đang trống.`;
  }
  if (field.max !== undefined) {
    const len = field.kind === "code" ? text.length : trimmed.length;
    if (len > field.max) {
      return `Ô ${label} tối đa ${field.max} ký tự.`;
    }
  }
  return null;
}

export function elementProblems(
  elements: readonly SlideElement[] | undefined,
  packProblems?: (element: PackElement) => readonly BlockProblem[]
): ElementProblem[] {
  if (!elements || elements.length === 0) return [];
  const problems: ElementProblem[] = [];

  elements.forEach((element, index) => {
    const form = formForElement(element);
    if (!form) {
      if (packProblems && element.type.includes(".")) {
        for (const item of packProblems(element as PackElement)) {
          problems.push({ index, path: item.path, message: item.message });
        }
      }
      return;
    }
    const record = element as unknown as Record<string, unknown>;

    for (const field of form.fields) {
      const msg = validateFieldValue(field, field.label, record[field.path], element);
      if (msg) problems.push({ index, path: field.path, message: msg });
    }

    for (const list of form.lists) {
      const items = Array.isArray(record[list.path]) ? (record[list.path] as unknown[]) : [];
      if (items.length < list.min) {
        problems.push({
          index,
          path: list.path,
          message: `${list.label} cần ít nhất ${list.min} mục.`,
        });
      } else if (items.length > list.max) {
        problems.push({
          index,
          path: list.path,
          message: `${list.label} tối đa ${list.max} mục.`,
        });
      }

      items.forEach((item, itemIdx) => {
        for (const field of list.fields) {
          const isStringList = field.path === "";
          const value = isStringList
            ? item
            : item && typeof item === "object"
              ? (item as Record<string, unknown>)[field.path]
              : undefined;
          const label = isStringList ? itemTitle(list, itemIdx) : field.label;
          const fullPath = isStringList
            ? `${list.path}.${itemIdx}`
            : `${list.path}.${itemIdx}.${field.path}`;
          const msg = validateFieldValue(field, label, value, element);
          if (msg) problems.push({ index, path: fullPath, message: msg });
        }
      });
    }
  });

  return problems;
}

export function deckProblem(
  deck: SlideDeckSpec,
  labelOf: (type: SlideElementType) => string,
  packProblems?: (element: PackElement) => readonly BlockProblem[]
): string | null {
  for (const slide of deck.slides) {
    const elements = slide.elements;
    if (!elements || elements.length === 0) continue;
    const [first] = elementProblems(elements, packProblems);
    if (!first) continue;
    const element = elements[first.index];
    const blockLabel = element ? labelOf(element.type) : "";
    const detail = first.message.charAt(0).toLowerCase() + first.message.slice(1);
    const inList = first.path.includes(".");
    const hint = detail.includes("trống")
      ? inList
        ? " Điền vào hoặc xóa mục này để lưu."
        : " Điền vào hoặc xóa khối này để lưu."
      : "";
    return `Slide ${slide.slide_number}, khối "${blockLabel}": ${detail}${hint}`;
  }
  return null;
}

/** Đổi mảng số dòng [2, 4, 5, 6] thành "2, 4-6". */
export function formatHighlightLines(lines: readonly number[] | undefined): string {
  if (!lines || lines.length === 0) return "";
  const sorted = [...new Set(lines.filter((n) => Number.isInteger(n) && n >= 1))].sort(
    (a, b) => a - b
  );
  const parts: string[] = [];
  let i = 0;
  while (i < sorted.length) {
    const start = sorted[i];
    let end = start;
    while (i + 1 < sorted.length && sorted[i + 1] === end + 1) {
      i += 1;
      end = sorted[i];
    }
    parts.push(start === end ? String(start) : `${start}-${end}`);
    i += 1;
  }
  return parts.join(", ");
}

/** Đọc chuỗi "2, 4-6" thành mảng số dòng [2, 4, 5, 6]. */
export function parseHighlightLines(raw: string): { lines: number[]; error?: string } {
  const trimmed = raw.trim();
  if (!trimmed) return { lines: [] };
  const result = new Set<number>();
  for (const part of trimmed.split(",")) {
    const token = part.trim();
    if (!token) continue;
    const range = token.match(/^(\d+)\s*-\s*(\d+)$/);
    if (range) {
      const start = Number(range[1]);
      const end = Number(range[2]);
      if (start < 1 || end < start) {
        return { lines: [], error: "Khoảng dòng không hợp lệ (ví dụ: 2, 4-6)." };
      }
      if (result.size + (end - start + 1) > HIGHLIGHT_LINES_MAX) {
        return { lines: [], error: `Tối đa ${HIGHLIGHT_LINES_MAX} dòng tô sáng.` };
      }
      for (let n = start; n <= end; n += 1) result.add(n);
      continue;
    }
    if (!/^\d+$/.test(token)) {
      return { lines: [], error: "Nhập số dòng cách nhau bằng dấu phẩy (ví dụ: 2, 4-6)." };
    }
    const num = Number(token);
    if (num < 1) {
      return { lines: [], error: "Số dòng phải từ 1 trở lên." };
    }
    result.add(num);
    if (result.size > HIGHLIGHT_LINES_MAX) {
      return { lines: [], error: `Tối đa ${HIGHLIGHT_LINES_MAX} dòng tô sáng.` };
    }
  }
  return { lines: [...result].sort((a, b) => a - b) };
}
