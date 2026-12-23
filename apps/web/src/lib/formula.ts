import katex from "katex";

/** Đổi công thức LaTeX thành HTML cho SlideCanvas, giống như trong video. */
export function renderFormulaHtml(latex: string): string {
  return katex.renderToString(latex, { displayMode: true, throwOnError: false });
}
