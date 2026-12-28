// Chạy trong apps/e2e: node --test gallery/language-elements.test.mjs. Không cần trình duyệt.
import assert from "node:assert/strict";
import test from "node:test";
import { loadRenderSlide } from "./build.ts";
import { GENERAL_ELEMENTS, LANGUAGE_ELEMENTS } from "./language-elements.ts";

const renderSlide = await loadRenderSlide();
const html = (element, options = {}) => renderSlide({ slide: { elements: [element] }, ...options });
const visible = (markup) =>
  markup
    .replace(/<span class="katex-mathml">.*?<\/math><\/span>/g, "")
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ");
const count = (markup, pattern) => (markup.match(pattern) ?? []).length;

for (const [type, { short }] of Object.entries({ ...LANGUAGE_ELEMENTS, ...GENERAL_ELEMENTS })) {
  test(`${type}: có mặt trên slide, trừ bố cục không còn chỗ`, () => {
    assert.match(html(short), new RegExp(`data-element="${type}"`));
    for (const layout of ["title", "two_column", "visual_focus"]) {
      const markup = renderSlide({ slide: { elements: [short], layout } });
      assert.doesNotMatch(markup, /data-element/, layout);
    }
  });
}

test("từ vựng: đủ thông tin, từ khóa trong câu ví dụ được in đậm", () => {
  const markup = html(LANGUAGE_ELEMENTS.vocab_card.short);
  for (const text of ["schedule", "/ˈʃedjuːl/", "lịch trình, thời gian biểu", "What is your"]) {
    assert.ok(visible(markup).includes(text), text);
  }
  assert.match(markup, /<strong[^>]*>schedule<\/strong>/);
  assert.equal(count(html(LANGUAGE_ELEMENTS.vocab_card.long), /data-vocab="/g), 6);
});

test("từ vựng: in đậm không phân biệt hoa thường, từ có ký tự đặc biệt không gây lỗi", () => {
  const item = { term: "deforestation", meaning: "phá rừng", example: "Deforestation is bad." };
  assert.match(html({ type: "vocab_card", items: [item] }), /<strong[^>]*>Deforestation<\/strong>/);
  const odd = { term: "C++ (n.)", meaning: "ngôn ngữ", example: "I like C++ (n.) a lot." };
  assert.match(html({ type: "vocab_card", items: [odd] }), /<strong[^>]*>C\+\+ \(n\.\)<\/strong>/);
});

test("ngữ pháp: các ô nối bằng dấu cộng, ô trọng tâm được đánh dấu", () => {
  const markup = html(LANGUAGE_ELEMENTS.grammar_pattern.short);
  assert.equal(count(markup, /data-slot="/g), 3);
  assert.equal(count(markup, /data-highlight="true"/g), 1);
  assert.match(visible(markup), /S .*\+ .*have \/ has \+ V3/);
});

test("ngữ pháp: không đặt dấu cộng cạnh ô chỉ có dấu câu", () => {
  const slots = [{ text: "If" }, { text: "," }, { text: "S" }];
  assert.equal(count(html({ type: "grammar_pattern", slots }), /data-plus/g), 0);
  const words = [{ text: "If" }, { text: "S" }, { text: "V" }];
  assert.equal(count(html({ type: "grammar_pattern", slots: words }), /data-plus/g), 2);
});

test("hội thoại: mỗi người một bên, ghi rõ bên thì theo bên đó", () => {
  const sides = (turns) =>
    [...html({ type: "dialogue_bubbles", turns }).matchAll(/data-side="(\w+)"/g)].map((m) => m[1]);
  const turn = (speaker, side) => ({ speaker, side, text: "Hi" });
  assert.deepEqual(sides([turn("A"), turn("B"), turn("B"), turn("A")]), ["left", "right", "right", "left"]);
  assert.deepEqual(sides([turn("A", "right"), turn("B", "left")]), ["right", "left"]);
});

test("câu sai chỉ gạch phần khác câu đúng", () => {
  const markup = html(LANGUAGE_ELEMENTS.error_correction_pair.short);
  assert.match(markup, /<s[^>]*>go<\/s>/);
  assert.match(markup, /<strong[^>]*>goes<\/strong>/);
  assert.ok(visible(markup).includes("✗") && visible(markup).includes("✓"));
});

test("câu sai thừa chữ thì chỉ gạch chữ thừa", () => {
  const pairs = [{ incorrect: "He is go home.", correct: "He go home." }];
  const markup = html({ type: "error_correction_pair", pairs });
  assert.match(markup, /<s[^>]*>is<\/s>/);
  assert.doesNotMatch(markup, /<strong[^>]*><\/strong>/);
});

test("khối ngoại ngữ không đọc dấu đô la và không nhận HTML", () => {
  const turns = [{ speaker: "A", text: "It costs $5 or $6, <b>right</b>?" }];
  const markup = html({ type: "dialogue_bubbles", turns });
  assert.doesNotMatch(markup, /class="katex"|<b>right/);
});

test("khối dùng chung vẽ được công thức trong câu", () => {
  for (const { short } of Object.values(GENERAL_ELEMENTS)) {
    assert.match(html(short), /class="katex"/);
    assert.doesNotMatch(visible(html(short)), /\$/);
  }
});

test("mục tiêu: có nhãn bậc Bloom khi được ghi", () => {
  const text = visible(html(GENERAL_ELEMENTS.objective_list.short));
  assert.ok(text.includes("Nhận biết") && text.includes("Vận dụng"));
  const bare = { type: "objective_list", items: [{ text: "Hiểu bài" }] };
  assert.equal(count(html(bare), /data-bloom="/g), 0);
});

test("trắc nghiệm: mặc định hiện đáp án và lời giải", () => {
  const markup = html(GENERAL_ELEMENTS.mini_quiz.short);
  assert.equal(count(markup, /data-option="/g), 3);
  assert.equal(count(markup, /data-correct="true"/g), 1);
  assert.match(markup, /data-option="1"[^>]*data-correct="true"/);
  assert.match(visible(markup), /Đáp án B/);
});

test("trắc nghiệm: chưa lộ đáp án thì HTML không có dấu vết, chỗ trống vẫn giữ nguyên", () => {
  const { short } = GENERAL_ELEMENTS.mini_quiz;
  const hidden = html(short, { revealAnswer: false });
  assert.equal(count(hidden, /data-option="/g), 3);
  assert.doesNotMatch(hidden, /data-correct/);
  assert.match(hidden, /data-explanation[^>]*visibility:hidden/);
  // Ba đáp án vẽ giống hệt nhau, không cái nào nổi hơn.
  const styles = [...hidden.matchAll(/data-option="\d"[^>]*style="([^"]*)"/g)].map((m) => m[1]);
  assert.equal(styles.length, 3);
  assert.equal(new Set(styles).size, 1);
});
