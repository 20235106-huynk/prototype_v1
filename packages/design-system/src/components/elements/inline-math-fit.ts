import { KATEX_SCALE, TEXT_RATIO, countLines, keepWiderPart, rowWidth } from "../text-metrics.ts";
import { splitInlineMath } from "./inline-math.ts";

export const TALL_INLINE_MATH = /\\([dt]?frac|int|sum|prod|lim)/;

/**
 * Ước chiều cao đoạn chữ có thể xen công thức `$...$`.
 * Bề ngang công thức tính bằng rowWidth; dòng có phân số/tích phân/tổng được tính cao hơn.
 */
export function inlineMathTextHeight(
  text: string,
  width: number,
  fontSize: number,
  lineHeight: number,
  ratio = TEXT_RATIO
): number {
  if (!text) return 0;
  const segments = splitInlineMath(text);
  const hasMath = segments.some((seg) => seg.math);
  if (!hasMath) {
    return countLines(text, width, fontSize, ratio) * fontSize * lineHeight;
  }

  const safeWidth = Math.max(fontSize, width);
  const charW = fontSize * ratio;
  let totalHeight = 0;
  let lineW = 0;
  let lineHasMath = false;
  let lineHasTall = false;

  const finishLine = () => {
    const mult = lineHasTall
      ? Math.max(lineHeight, 2.35)
      : lineHasMath
        ? Math.max(lineHeight, 1.55)
        : lineHeight;
    totalHeight += fontSize * mult;
    lineW = 0;
    lineHasMath = false;
    lineHasTall = false;
  };

  const addToken = (tokenW: number, isMath: boolean, isTall: boolean) => {
    if (lineW > 0 && lineW + tokenW > safeWidth) {
      finishLine();
    }
    if (tokenW > safeWidth) {
      const extraLines = Math.ceil(tokenW / safeWidth) - 1;
      lineHasMath = lineHasMath || isMath;
      lineHasTall = lineHasTall || isTall;
      for (let k = 0; k < extraLines; k += 1) {
        finishLine();
        lineHasMath = isMath;
        lineHasTall = isTall;
      }
      lineW = tokenW % safeWidth || safeWidth;
    } else {
      lineW += tokenW;
    }
    lineHasMath = lineHasMath || isMath;
    lineHasTall = lineHasTall || isTall;
  };

  for (const seg of segments) {
    if (seg.math) {
      const mathW = Math.max(1, rowWidth(keepWiderPart(seg.text))) * fontSize * KATEX_SCALE * 1.08;
      addToken(mathW, true, TALL_INLINE_MATH.test(seg.text));
      continue;
    }
    const paragraphs = seg.text.normalize("NFC").split("\n");
    for (let p = 0; p < paragraphs.length; p += 1) {
      if (p > 0) finishLine();
      const words = paragraphs[p].split(" ");
      for (let w = 0; w < words.length; w += 1) {
        if (w > 0 && lineW > 0) {
          lineW += charW;
        }
        const word = words[w];
        if (!word) continue;
        addToken(word.length * charW, false, false);
      }
    }
  }

  finishLine();
  return totalHeight;
}
