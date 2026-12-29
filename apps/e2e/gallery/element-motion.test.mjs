// Chạy trong apps/e2e: node --test gallery/element-motion.test.mjs. Không cần trình duyệt.
import assert from "node:assert/strict";
import test from "node:test";
import { loadRenderSlide } from "./build.ts";
import { HUMANITIES_ELEMENTS } from "./humanities-elements.ts";
import { GENERAL_ELEMENTS, LANGUAGE_ELEMENTS } from "./language-elements.ts";
import { STEM_ELEMENTS } from "./stem-elements.ts";

const renderSlide = await loadRenderSlide();
const html = (element, motion, slide = {}) =>
  renderSlide({ slide: { elements: [element], ...slide }, motion });

/** Độ mờ của từng phần tử mang thuộc tính này, theo thứ tự. */
const opacities = (markup, attribute) =>
  [...markup.matchAll(new RegExp(`<[^>]*${attribute}="\\d+"[^>]*>`, "g"))].map((m) =>
    Number(m[0].match(/[;"]opacity:([\d.]+)/)?.[1] ?? 1)
  );
const only = (shown) => ({ progressRatio: 0.5, getStepProgress: (step) => (step < shown ? 1 : 0) });

const timeline = HUMANITIES_ELEMENTS.timeline_strip;
const many = { type: "timeline_strip", milestones: Array(7).fill({ period: "1945", title: "Mốc" }) };
const CASES = [
  ["step_derivation", STEM_ELEMENTS.step_derivation.long, "data-step"],
  ["timeline_strip ngang", timeline.short, "data-milestone"],
  ["timeline_strip dọc", many, "data-milestone"],
  ["dialogue_bubbles", LANGUAGE_ELEMENTS.dialogue_bubbles.long, "data-turn"],
];

for (const [name, element, attribute] of CASES) {
  test(`${name}: chỉ các bước đã tới mới hiện, chỗ trống giữ nguyên`, () => {
    const shown = opacities(html(element, only(1)), attribute);
    assert.ok(shown.length > 1);
    assert.deepEqual(shown, shown.map((_, i) => (i === 0 ? 1 : 0)));

    const strip = (markup) => markup.replace(/;?opacity:[\d.]+/g, "");
    assert.equal(strip(html(element, only(1))), strip(html(element)));
  });

  test(`${name}: xem trên web hoặc tắt hiệu ứng thì hiện đủ`, () => {
    const done = { headerOpacity: 1, headerTranslateY: 0, contentOpacity: 1, getItemOpacity: () => 1 };
    for (const markup of [html(element), html(element, done), html(element, only(99))]) {
      assert.ok(opacities(markup, attribute).every((value) => value === 1));
    }
    assert.equal(html(element, done), html(element));
  });
}

test("getStepProgress nhận đúng tổng số bước", () => {
  const totals = new Set();
  html(many, { getStepProgress: (_, total) => (totals.add(total), 1) });
  assert.deepEqual([...totals], [7]);
});

test("đường nối trên trục thời gian không chạy trước mốc", () => {
  const element = { ...timeline.short };
  const connectors = opacities(html(element, only(1)), "data-connector");
  assert.equal(connectors.length, element.milestones.length - 1);
  assert.ok(connectors.every((value) => value === 0));
  const verticals = opacities(html(many, only(2)), "data-connector");
  assert.deepEqual(verticals, [1, 0, 0, 0, 0, 0]);
});

test("câu trắc nghiệm trong video giấu đáp án tới 70% slide", () => {
  const quiz = GENERAL_ELEMENTS.mini_quiz.short;
  assert.doesNotMatch(html(quiz, { progressRatio: 0.69 }), /data-correct/);
  assert.match(html(quiz, { progressRatio: 0.7 }), /data-correct/);
  assert.match(html(quiz), /data-correct/);
  // Người trình chiếu đã chọn giấu thì tiến độ không được làm lộ.
  const hidden = renderSlide({ slide: { elements: [quiz] }, revealAnswer: false, motion: { progressRatio: 1 } });
  assert.doesNotMatch(hidden, /data-correct/);
});
