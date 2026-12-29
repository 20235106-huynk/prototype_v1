// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { fitSlide } from "../fit-slide.ts";

const fit = (element, bullets = []) =>
  fitSlide(
    {
      slide_number: 1,
      layout: "bullets",
      title: "Unit 1",
      bullets,
      left_column: [],
      right_column: [],
      source_citations: [],
      elements: [element],
    },
    { deckTitle: "Tiếng Anh 10", showCitations: true, showImagePlaceholder: false, reserveSubtitleSpace: false }
  );
const long = "They have been living in this neighbourhood since the beginning of the year ".repeat(7).trim();
const label = long.slice(0, 160);

const CASES = {
  vocab_card: [
    { items: [{ term: "think", ipa: "/θɪŋk/", meaning: "suy nghĩ" }] },
    { items: Array(8).fill({ term: label, ipa: label, meaning: long, example: long }) },
  ],
  grammar_pattern: [
    { slots: [{ text: "S" }, { text: "V", highlight: true }] },
    { slots: Array(8).fill({ text: label, role: label }), example: long, note: long },
  ],
  dialogue_bubbles: [
    { turns: [{ speaker: "A", text: "Hello" }, { speaker: "B", text: "Hi" }] },
    { turns: Array(8).fill({ speaker: "A", text: long, translation: long }) },
  ],
  error_correction_pair: [
    { pairs: [{ incorrect: "He go", correct: "He goes" }] },
    { pairs: Array(6).fill({ incorrect: long, correct: `${long}s`, explanation: long }) },
  ],
  objective_list: [
    { items: [{ text: "Nêu được $F = ma$", bloom_level: "remember" }] },
    { items: Array(8).fill({ text: long, bloom_level: "apply" }) },
  ],
  key_takeaways: [{ items: ["Ý một", "Ý hai"] }, { items: Array(8).fill(long) }],
  mini_quiz: [
    { question: "$1 + 1$ bằng mấy?", options: ["1", "2", "3"], correct_index: 1 },
    { question: long, options: Array(4).fill(long), correct_index: 0, explanation: long },
  ],
};

for (const [type, [short, big]] of Object.entries(CASES)) {
  test(`${type}: khối ngắn giữ cỡ chữ lớn nhất`, () => {
    const result = fit({ type, ...short }, ["Ý một", "Ý hai"]);
    assert.equal(result.bodyScale, 1);
    assert.equal(result.tooDense, false);
  });
  test(`${type}: khối quá dài bị báo là khó đọc`, () => {
    assert.equal(fit({ type, ...big }).tooDense, true);
  });
}
