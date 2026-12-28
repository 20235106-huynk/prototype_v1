export interface InlineMathSegment {
  math: boolean;
  text: string;
}

/**
 * Tách câu chữ có công thức xen giữa `$...$` thành các đoạn chữ thường và đoạn LaTeX.
 * - `\$` là dấu đô la thật.
 * - Dấu `$` mở không đứng trước khoảng trắng; dấu `$` đóng không đứng sau khoảng trắng
 *   và không đứng ngay trước chữ số.
 * - Cặp rỗng (`$$`) hoặc không ghép được cặp thì giữ nguyên chữ; các đoạn chữ liền nhau gộp làm một.
 */
export function splitInlineMath(text: string): InlineMathSegment[] {
  if (!text) return [];

  const segments: InlineMathSegment[] = [];
  let plain = "";

  const flushPlain = () => {
    if (plain) {
      segments.push({ math: false, text: plain });
      plain = "";
    }
  };

  let i = 0;
  while (i < text.length) {
    if (text[i] === "\\" && text[i + 1] === "$") {
      plain += "$";
      i += 2;
      continue;
    }

    if (text[i] === "$") {
      // Cặp rỗng $$ giữ nguyên là chữ thường.
      if (text[i + 1] === "$") {
        plain += "$$";
        i += 2;
        continue;
      }

      // Dấu $ mở không được ở cuối chuỗi hoặc đứng trước khoảng trắng.
      if (i + 1 < text.length && !/\s/.test(text[i + 1])) {
        let close = -1;
        let j = i + 1;
        while (j < text.length) {
          if (text[j] === "\\" && (text[j + 1] === "$" || text[j + 1] === "\\")) {
            j += 2;
            continue;
          }
          if (text[j] === "$") {
            const validClose =
              j > i + 1 &&
              !/\s/.test(text[j - 1]) &&
              !(j + 1 < text.length && /\d/.test(text[j + 1]));
            if (validClose) {
              close = j;
            }
            // Dấu $ không thoát không thể nằm bên trong công thức, dừng tìm cặp cho dấu mở này.
            break;
          }
          j += 1;
        }

        if (close > i + 1) {
          flushPlain();
          segments.push({ math: true, text: text.slice(i + 1, close) });
          i = close + 1;
          continue;
        }
      }
    }

    plain += text[i];
    i += 1;
  }

  flushPlain();
  return segments;
}
