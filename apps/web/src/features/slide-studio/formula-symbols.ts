/**
 * Danh sách ký hiệu LaTeX hay dùng và hàm chèn ký hiệu tại vị trí con trỏ.
 * Hàm thuần, không phụ thuộc React để Node test chạy thẳng.
 */
export interface FormulaSymbol {
  /** Chữ hiển thị trên nút. */
  label: string;
  /** Tên tiếng Việt dùng cho tooltip và trình đọc màn hình. */
  name: string;
  before: string;
  after: string;
}

export const FORMULA_SYMBOLS: readonly FormulaSymbol[] = [
  { label: "a/b", name: "Phân số", before: "\\frac{", after: "}{}" },
  { label: "√", name: "Căn bậc hai", before: "\\sqrt{", after: "}" },
  { label: "x²", name: "Số mũ", before: "^{", after: "}" },
  { label: "xₙ", name: "Chỉ số dưới", before: "_{", after: "}" },
  { label: "±", name: "Cộng trừ", before: "\\pm ", after: "" },
  { label: "≠", name: "Khác", before: "\\ne ", after: "" },
  { label: "≤", name: "Nhỏ hơn hoặc bằng", before: "\\le ", after: "" },
  { label: "≥", name: "Lớn hơn hoặc bằng", before: "\\ge ", after: "" },
  { label: "Δ", name: "Delta", before: "\\Delta ", after: "" },
  { label: "π", name: "Pi", before: "\\pi ", after: "" },
];

/** Chèn ký hiệu vào đoạn [start, end] và trả về chữ mới cùng vị trí con trỏ. */
export function insertSymbol(
  text: string,
  start: number,
  end: number,
  symbol: FormulaSymbol
): { text: string; caret: number } {
  const from = Math.max(0, Math.min(start, text.length));
  const to = Math.max(from, Math.min(end, text.length));
  const head = text.slice(0, from);
  const tail = text.slice(to);

  if (!symbol.after) {
    return {
      text: head + symbol.before + tail,
      caret: from + symbol.before.length,
    };
  }

  const selected = text.slice(from, to);
  const nextText = head + symbol.before + selected + symbol.after + tail;
  if (!selected) {
    return { text: nextText, caret: from + symbol.before.length };
  }
  const emptyHole = symbol.after.indexOf("{}");
  const caret =
    emptyHole >= 0
      ? from + symbol.before.length + selected.length + emptyHole + 1
      : from + symbol.before.length + selected.length + symbol.after.length;
  return { text: nextText, caret };
}
