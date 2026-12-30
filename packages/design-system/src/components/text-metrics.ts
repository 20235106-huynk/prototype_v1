/**
 * Hàm đo chữ và công thức dùng chung giữa fit-slide.ts và element-fit.ts.
 * Chỉ dựa vào chữ, không đo DOM, để web và video cho cùng kết quả.
 */

/** Cỡ chữ KaTeX tự nhân thêm (.katex { font-size: 1.21em } trong katex.css). */
export const KATEX_SCALE = 1.21;

/** Bề ngang trung bình của một ký tự so với cỡ chữ, ước hơi rộng để chừa dư cho phông thay thế. */
export const TEXT_RATIO = 0.56;
export const BOLD_RATIO = 0.62;
export const MONO_RATIO = 0.61;

/** Số dòng khi ngắt theo từ; từ dài hơn một dòng thì bị cắt sang dòng sau. */
export function countLines(text: string, width: number, fontSize: number, ratio = TEXT_RATIO): number {
  const perLine = Math.max(1, Math.floor(width / (fontSize * ratio)));
  let lines = 0;
  // NFC để chữ Việt gõ dạng tách dấu không bị đếm mỗi dấu là một ký tự.
  for (const paragraph of text.normalize("NFC").split("\n")) {
    // -1: dòng còn trống. 0 trở lên: đã có chữ hoặc dấu cách thụt đầu dòng.
    let used = -1;
    lines += 1;
    for (const word of paragraph.split(" ")) {
      const next = used + 1 + word.length;
      if (next <= perLine) {
        used = next;
        continue;
      }
      if (used >= 0) lines += 1;
      lines += Math.ceil(word.length / perLine) - 1;
      used = word.length % perLine || perLine;
    }
  }
  return lines;
}

export const sum = (values: number[]) => values.reduce((total, value) => total + value, 0);

/** Vị trí ngay sau dấu } khớp với dấu { ở vị trí open. */
export function groupEnd(latex: string, open: number): number {
  let depth = 0;
  for (let i = open; i < latex.length; i += 1) {
    if (latex[i] === "\\") i += 1;
    else if (latex[i] === "{") depth += 1;
    else if (latex[i] === "}" && --depth === 0) return i + 1;
  }
  return latex.length;
}

/** Phân số chỉ rộng bằng phần dài hơn của tử và mẫu: thay cả phân số bằng phần đó. */
export function keepWiderPart(latex: string): string {
  const frac = /\\[dt]?frac\s*\{/.exec(latex);
  if (!frac) return latex;
  const open = frac.index + frac[0].length - 1;
  const numeratorEnd = groupEnd(latex, open);
  const denominatorOpen = latex.indexOf("{", numeratorEnd);
  if (denominatorOpen < 0) return latex;
  const denominatorEnd = groupEnd(latex, denominatorOpen);
  const numerator = keepWiderPart(latex.slice(open + 1, numeratorEnd - 1));
  const denominator = keepWiderPart(latex.slice(denominatorOpen + 1, denominatorEnd - 1));
  const wider = rowWidth(numerator) > rowWidth(denominator) ? numerator : denominator;
  return latex.slice(0, frac.index) + wider + keepWiderPart(latex.slice(denominatorEnd));
}

const OPERATORS =
  /[=+<>-]|\\(cdot|times|div|pm|mp|leq?|geq?|neq?|approx|equiv|mid|to|Rightarrow|Leftrightarrow|in|subset|cup|cap)(?![a-zA-Z])/g;

/** Bề ngang một dòng công thức, tính theo em, từ các ký hiệu nhìn thấy. */
export function rowWidth(row: string): number {
  const glyphs = row
    .replace(/\\(begin|end)\{[^{}]*\}/g, "")
    .replace(/\\(left|right|text|mathrm)(?![a-zA-Z])/g, "")
    .replace(/\\[,;:! ]/g, "")
    .replace(/\\q?quad/g, "xx")
    .replace(/\\(sin|cos|tan|cot|log|ln|lim|max|min)(?![a-zA-Z])/g, "$1")
    .replace(OPERATORS, "=")
    .replace(/\\[a-zA-Z]+/g, "x")
    .replace(/[{}^_&\s]/g, "");
  const operators = glyphs.split("=").length - 1;
  const brackets = glyphs.replace(/[^()[\]|]/g, "").length;
  // Dấu phép tính kèm khoảng trống hai bên rộng khoảng gấp đôi chữ, ngoặc thì hẹp.
  return operators * 1.2 + brackets * 0.39 + (glyphs.length - operators - brackets) * 0.62;
}

export function fitFormulaSize(latex: string, width: number, maxSize = 34): number {
  const rows = keepWiderPart(latex).split("\\\\");
  const widest = Math.max(1, ...rows.map(rowWidth));
  return Math.min(maxSize, width / (widest * KATEX_SCALE));
}

/** Chiều cao các dòng, tính theo em. Chỉ dòng có phân số, tích phân, tổng mới cao hơn. */
export function stackedRowsHeight(latex: string): number {
  const rows = latex.trim().replace(/\\\\$/, "").split("\\\\");
  return sum(rows.map((row) => (/\\([dt]?frac|int|sum|prod|lim)/.test(row) ? 2.6 : 1.4)));
}

/** Tách các khối \begin{tên}…\end{tên} khỏi công thức; mỗi khối để lại một chữ "x". */
function splitBlocks(latex: string): { outside: string; bodies: string[] } {
  const bodies: string[] = [];
  let outside = "";
  let copied = 0;
  let open: { name: string; start: number; bodyStart: number } | null = null;
  // Duyệt một lượt: biểu thức tìm cả cặp trong một lần sẽ rất chậm với công thức dài bất thường.
  for (const mark of latex.matchAll(/\\(begin|end)\{([^{}]+)\}/g)) {
    const [text, kind, name] = mark;
    if (!open) {
      if (kind === "begin") open = { name, start: mark.index, bodyStart: mark.index + text.length };
    } else if (kind === "end" && name === open.name) {
      bodies.push(latex.slice(open.bodyStart, mark.index));
      outside += latex.slice(copied, open.start) + "x";
      copied = mark.index + text.length;
      open = null;
    }
  }
  return { outside: outside + latex.slice(copied), bodies };
}

export function formulaHeight(latex: string, size: number, boxSpacing = 0): number {
  // Các khối \begin…\end đứng cạnh nhau (ma trận) thì chỉ khối cao nhất quyết định chiều cao.
  const { outside, bodies } = splitBlocks(latex);
  const tallestBlock = Math.max(1.4, ...bodies.map(stackedRowsHeight));
  const em = stackedRowsHeight(outside) + tallestBlock - 1.4;
  const katexSize = size * KATEX_SCALE;
  // KaTeX chế độ display chừa thêm 1em trên và dưới.
  return boxSpacing + katexSize * 2 + em * katexSize;
}
