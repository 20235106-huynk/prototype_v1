import katex from "katex";

/** Đổi công thức LaTeX thành HTML cho SlideCanvas, giống như trong video. */
export function renderFormulaHtml(latex: string, inline = false): string | null {
  if (!latex.trim()) return null;
  try {
    return katex.renderToString(latex, { displayMode: !inline, throwOnError: false });
  } catch {
    return null;
  }
}

/**
 * Kiểm tra ngoặc nhóm `{...}` trong chuỗi LaTeX (bỏ qua ngoặc thoát `\{`, `\}` và xử lý `\\{`).
 * Trả về dòng cảnh báo ngắn nếu ngoặc chưa đóng khít, hoặc `null` nếu hợp lệ.
 */
export function getLatexBraceWarning(latex: string | null | undefined): string | null {
  if (!latex) return null;

  let depth = 0;
  let extraClosing = 0;
  let backslashes = 0;

  for (let i = 0; i < latex.length; i += 1) {
    const ch = latex[i];
    if (ch === "\\") {
      backslashes += 1;
      continue;
    }

    const escaped = backslashes % 2 === 1;
    backslashes = 0;

    if (escaped) continue;
    if (ch === "{") {
      depth += 1;
    } else if (ch === "}") {
      if (depth > 0) {
        depth -= 1;
      } else {
        extraClosing += 1;
      }
    }
  }

  if (depth > 0 && extraClosing > 0) {
    return "Ngoặc {...} trong công thức LaTeX chưa khớp (vừa thừa vừa thiếu dấu đóng ngoặc).";
  }
  if (depth > 0) {
    return `Công thức LaTeX còn thiếu ${depth} dấu đóng ngoặc "}".`;
  }
  if (extraClosing > 0) {
    return `Công thức LaTeX đang thừa ${extraClosing} dấu đóng ngoặc "}".`;
  }
  return null;
}
