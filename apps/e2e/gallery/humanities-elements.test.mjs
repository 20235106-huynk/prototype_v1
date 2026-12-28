// Chạy trong apps/e2e: node --test gallery/humanities-elements.test.mjs. Không cần trình duyệt.
import assert from "node:assert/strict";
import test from "node:test";
import { loadRenderSlide } from "./build.ts";
import { HUMANITIES_ELEMENTS } from "./humanities-elements.ts";

const renderSlide = await loadRenderSlide();
const html = (element, slide = {}, options = {}) =>
  renderSlide({ slide: { elements: [element], ...slide }, ...options });
/** Chỉ lấy chữ trong khối, bỏ chân trang (chân trang cũng có mã sec_XX). */
const visible = (markup) =>
  markup
    .slice(markup.indexOf("data-element="), markup.indexOf("Slide 1"))
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .replace(/Vật lý 10.*/, "");
const count = (markup, pattern) => (markup.match(pattern) ?? []).length;
const beside = { layout: "image_split", image_url: "data:image/svg+xml,<svg/>" };

for (const [type, { short }] of Object.entries(HUMANITIES_ELEMENTS)) {
  test(`${type}: có mặt trên slide, trừ bố cục không còn chỗ`, () => {
    assert.match(html(short), new RegExp(`data-element="${type}"`));
    for (const layout of ["title", "two_column", "visual_focus"]) {
      assert.doesNotMatch(html(short, { layout }), /data-element/, layout);
    }
  });
}

test("số liệu: mỗi mục một thẻ, tiền đô la là chữ thường", () => {
  const markup = html(HUMANITIES_ELEMENTS.stat_cards.long);
  assert.equal(count(markup, /data-stat="/g), 3);
  assert.doesNotMatch(markup, /class="katex"/);
  assert.ok(visible(markup).includes("$1.250,75"));
});

test("nguồn chỉ hiện khi giáo viên bật trích dẫn", () => {
  const { stat_cards, source_quote } = HUMANITIES_ELEMENTS;
  for (const element of [stat_cards.long, source_quote.long]) {
    assert.ok(visible(html(element)).includes("sec_02"));
    assert.ok(!visible(html(element, {}, { showCitations: false })).includes("sec_02"));
  }
  // Tác giả của câu trích không phải mã nguồn nên luôn hiện.
  const hidden = visible(html(source_quote.short, {}, { showCitations: false }));
  assert.ok(hidden.includes("Hồ Chí Minh"));
});

test("trục thời gian: đủ mốc đúng thứ tự, cạnh hình thì xếp dọc", () => {
  const { short } = HUMANITIES_ELEMENTS.timeline_strip;
  const markup = html(short);
  assert.equal(count(markup, /data-milestone="/g), 3);
  assert.match(visible(markup), /1945.*1954.*1975/);
  assert.match(markup, /data-direction="horizontal"/);
  assert.match(html(short, beside), /data-direction="vertical"/);
});

test("trục thời gian trên năm mốc thì xếp dọc cho đủ chỗ", () => {
  const milestones = Array.from({ length: 8 }, (_, i) => ({ period: String(1900 + i), title: "Mốc" }));
  const markup = html({ type: "timeline_strip", milestones });
  assert.equal(count(markup, /data-milestone="/g), 8);
  assert.match(markup, /data-direction="vertical"/);
});

test("nhân quả có mũi tên ở mỗi hàng, đối chiếu thì không", () => {
  const { short, long } = HUMANITIES_ELEMENTS.cause_effect_matrix;
  assert.equal(count(html(short), /data-arrow="/g), 1);
  assert.equal(count(html(long), /data-arrow="/g), 0);
  assert.equal(count(html({ ...long, mode: undefined }), /data-arrow="/g), 4);
});

test("trích dẫn giữ xuống dòng và không thành HTML", () => {
  const markup = html({ type: "source_quote", quote: "Dòng một\nDòng <b>hai</b> $x$" });
  assert.match(markup, /pre-(wrap|line)/);
  assert.doesNotMatch(markup, /<b>hai|class="katex"/);
});
