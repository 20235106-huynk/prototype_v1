import katex from "katex";

/** Đổi công thức LaTeX thành HTML cho SlideCanvas, giống như trong video. */
export function renderFormulaHtml(latex: string): string {
  return katex.renderToString(latex, { displayMode: true, throwOnError: false });
}

/** Ngoặc { } mở và đóng có khớp nhau không. Không tính \{ \} vì đó là dấu ngoặc in ra. */
export function hasUnbalancedBraces(latex: string): boolean {
  let depth = 0;
  for (const [token] of latex.matchAll(/\\.|[{}]/g)) {
    if (token === "{") depth += 1;
    if (token === "}") depth -= 1;
    if (depth < 0) return true;
  }
  return depth !== 0;
}
