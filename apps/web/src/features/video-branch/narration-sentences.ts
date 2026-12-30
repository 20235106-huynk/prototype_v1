/**
 * Hàm thuần chia lời đọc thành từng câu để sửa và nghe riêng.
 * Chữ đã lưu thì theo cách chia máy chủ trả về. Chữ đang sửa thì tự chia theo cùng quy tắc với
 * split_sentences (apps/api/app/media/captions.py); đổi quy tắc ở đó thì đổi cả ở đây.
 */
import type { SentenceAudio } from "@lecture/design-system";

/** Vị trí của một câu trong lời đọc: từ start tới trước end. */
export interface Span {
  start: number;
  end: number;
}

export interface SentenceState {
  /** Chữ đã gộp khoảng trắng, dùng để đối chiếu với máy chủ. */
  text: string;
  /** Giọng đã lưu; null khi câu mới hoặc vừa sửa. */
  audio: SentenceAudio | null;
}

/** Máy dễ đọc sai câu quá ngắn nên ghép với câu bên cạnh. */
const MIN_SENTENCE_CHARS = 30;

const ABBREVIATIONS = new Set(
  "tp gs pgs ts ths ks bs cn gv hs sv tt đh mr mrs ms dr prof vs fig e.g i.e".split(" ")
);

export function normalizeSentence(text: string): string {
  return text.trim().split(/\s+/).join(" ");
}

function charCount(text: string): number {
  return [...text].length;
}

function trimSpan(script: string, start: number, end: number): Span | null {
  while (start < end && /\s/.test(script[start])) start += 1;
  while (end > start && /\s/.test(script[end - 1])) end -= 1;
  return start < end ? { start, end } : null;
}

/** Dấu chấm sau chữ viết tắt ("TP.") hoặc số thứ tự đầu câu ("1.") không phải chỗ hết câu. */
function endsWithAbbreviation(before: string): boolean {
  const stripped = before.trim();
  if (!stripped) return false;
  const lastToken = stripped.split(/\s+/).at(-1) ?? "";
  const clean = lastToken.replace(/^[("'`*_-]+/, "");
  return ABBREVIATIONS.has(clean.toLowerCase()) || (/^\d+$/.test(clean) && stripped === lastToken);
}

function splitLine(script: string, line: Span): Span[] {
  const spans: Span[] = [];
  const push = (start: number, end: number) => {
    const span = trimSpan(script, start, end);
    if (span) spans.push(span);
  };
  let start = line.start;
  for (const match of script.slice(line.start, line.end).matchAll(/(?<![.!?…。])([.!?…。]+)(\s+)/g)) {
    const markStart = line.start + match.index;
    if (match[1] === "." && endsWithAbbreviation(script.slice(start, markStart))) continue;
    push(start, markStart + match[1].length);
    start = markStart + match[0].length;
  }
  push(start, line.end);
  return spans;
}

/** Chia lời đọc thành các câu; câu ngắn ghép với câu sau, câu cuối thì ghép với câu trước. */
export function splitSpans(script: string): Span[] {
  const pieces: Span[] = [];
  for (const match of script.matchAll(/[^\r\n]+/g)) {
    const line = trimSpan(script, match.index, match.index + match[0].length);
    if (line) pieces.push(...splitLine(script, line));
  }

  const merged: Span[] = [];
  let pending: (Span & { size: number }) | null = null;
  for (const piece of pieces) {
    const size: number = charCount(script.slice(piece.start, piece.end));
    const current: Span & { size: number } = pending
      ? { start: pending.start, end: piece.end, size: pending.size + 1 + size }
      : { ...piece, size };
    if (current.size < MIN_SENTENCE_CHARS) {
      pending = current;
    } else {
      merged.push({ start: current.start, end: current.end });
      pending = null;
    }
  }
  if (pending) {
    const last = merged.at(-1);
    if (last) last.end = pending.end;
    else merged.push({ start: pending.start, end: pending.end });
  }
  return merged;
}

/** Tìm các câu máy chủ trả về trong lời đọc. Không khớp trọn lời đọc thì trả null. */
export function locateSpans(script: string, sentences: readonly string[]): Span[] | null {
  const spans: Span[] = [];
  let position = 0;
  for (const sentence of sentences) {
    let start = -1;
    for (const word of normalizeSentence(sentence).split(" ")) {
      while (position < script.length && /\s/.test(script[position])) position += 1;
      if (!word || !script.startsWith(word, position)) return null;
      if (start === -1) start = position;
      position += word.length;
    }
    spans.push({ start, end: position });
  }
  return spans.length > 0 && !script.slice(position).trim() ? spans : null;
}

/** Các dòng cần hiện trong khung sửa; luôn có ít nhất một dòng để gõ. */
export function editorSpans(
  script: string,
  saved: readonly Pick<SentenceAudio, "text">[]
): Span[] {
  const spans =
    locateSpans(
      script,
      saved.map((item) => item.text)
    ) ?? splitSpans(script);
  return spans.length > 0 ? spans : [{ start: 0, end: script.length }];
}

/** Thay chữ của một câu, giữ nguyên phần còn lại của lời đọc và dời vị trí các câu sau. */
export function replaceSpan(
  script: string,
  spans: readonly Span[],
  index: number,
  text: string
): { script: string; spans: Span[] } {
  const { start, end } = spans[index];
  const shift = text.length - (end - start);
  return {
    script: script.slice(0, start) + text + script.slice(end),
    spans: spans.map((span, i) => {
      if (i < index) return span;
      if (i === index) return { start, end: start + text.length };
      return { start: span.start + shift, end: span.end + shift };
    }),
  };
}

/** Giọng đã lưu của câu có đúng chữ này, hoặc null. */
export function savedVoice(
  text: string,
  saved: readonly SentenceAudio[]
): SentenceAudio | null {
  const wanted = normalizeSentence(text);
  return (
    saved.find((item) => item.audio_url && normalizeSentence(item.text) === wanted) ?? null
  );
}

/** Từng câu của lời đọc hiện tại, kèm giọng đã lưu nếu có. */
export function sentenceStates(
  script: string,
  saved: readonly SentenceAudio[]
): SentenceState[] {
  if (!script.trim()) return [];
  return editorSpans(script, saved).map(({ start, end }) => {
    const text = normalizeSentence(script.slice(start, end));
    return { text, audio: savedVoice(text, saved) };
  });
}
