import type { SlideCaption, SlideSpec } from "../types/slide";

export interface SubtitleCue {
  text: string;
  start: number;
}

const DEFAULT_MAX_CHARS = 95;

/** Chia lời đọc thành các dòng phụ đề theo câu và giới hạn ký tự mỗi dòng. */
export function splitSubtitleChunks(script: string, maxChars = DEFAULT_MAX_CHARS): string[] {
  const cleaned = (script || "").trim();
  if (!cleaned) return [];
  const sentences = cleaned
    .split(/(?<=[.!?…。])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);

  const chunks: string[] = [];
  for (const sentence of sentences) {
    if (sentence.length <= maxChars) {
      chunks.push(sentence);
    } else {
      const words = sentence.split(/\s+/);
      let current = "";
      for (const w of words) {
        if ((current + " " + w).trim().length > maxChars && current) {
          chunks.push(current.trim());
          current = w;
        } else {
          current = (current + " " + w).trim();
        }
      }
      if (current) chunks.push(current);
    }
  }
  return chunks;
}

/** Bỏ dấu Markdown (**, __, `) đi theo cặp, giữ nguyên mọi chữ và ký hiệu khác. */
export function displayText(text: string): string {
  return text
    .replace(/(?<![\p{L}\p{N}_])\*\*(?=\S)([\s\S]+?)(?<=\S)\*\*(?![\p{L}\p{N}_])/gu, "$1")
    .replace(/(?<![\p{L}\p{N}_])__(?=\S)([\s\S]+?)(?<=\S)__(?![\p{L}\p{N}_])/gu, "$1")
    .replace(/`([^`]+)`/g, "$1");
}

/** Tạo danh sách mốc phụ đề theo thời gian từ captions hoặc chia đều narration_script. */
export function subtitleCues(
  slide: Pick<SlideSpec, "narration_script" | "captions">,
  durationSec: number
): SubtitleCue[] {
  const captions: SlideCaption[] | null | undefined = slide.captions;
  if (captions && captions.length > 0) {
    const cues: SubtitleCue[] = [];
    for (const caption of captions) {
      const chunks = splitSubtitleChunks(displayText(caption.text));
      if (chunks.length === 0) continue;
      if (chunks.length === 1) {
        cues.push({ text: chunks[0], start: caption.start });
        continue;
      }
      const span = Math.max(0, caption.end - caption.start);
      const totalChars = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
      let offset = 0;
      for (const chunk of chunks) {
        cues.push({
          text: chunk,
          start: caption.start + (totalChars > 0 ? (span * offset) / totalChars : 0),
        });
        offset += chunk.length;
      }
    }
    return cues;
  }

  const chunks = splitSubtitleChunks(displayText(slide.narration_script || ""));
  if (chunks.length === 0) return [];
  const step = Math.max(0, durationSec) / chunks.length;
  return chunks.map((text, index) => ({
    text,
    start: index * step,
  }));
}

/** Chọn dòng phụ đề tại thời điểm timeSec; giữ dòng qua khoảng nghỉ và hiện sẵn dòng đầu. */
export function subtitleAt(cues: readonly SubtitleCue[], timeSec: number): string | null {
  if (cues.length === 0) return null;
  let active = cues[0].text;
  for (const cue of cues) {
    if (cue.start <= timeSec) {
      active = cue.text;
    }
  }
  return active;
}
