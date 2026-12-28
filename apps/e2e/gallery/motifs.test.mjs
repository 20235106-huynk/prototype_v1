// Chạy trong apps/e2e: node --test gallery/motifs.test.mjs (Node 22.18 trở lên). Không cần trình duyệt.
import assert from "node:assert/strict";
import test from "node:test";
import { loadRenderSlide } from "./build.ts";

const renderSlide = await loadRenderSlide();
const MOTIFS = ["blueprint_grid", "terminal_dots", "editorial_lines", "clean_cards"];
const html = (deck) => renderSlide({ slide: { bullets: ["Gia tốc tỉ lệ thuận với lực"] }, deck });
const layer = (markup) => /<div[^>]*data-motif="[^"]*"[^>]*>/.exec(markup)?.[0] ?? "";

test("bài không có họa tiết thì không có lớp nền", () => {
  assert.equal(layer(html({})), "");
  assert.equal(layer(html({ background_motif: "none" })), "");
});

test("họa tiết lạ thì bỏ qua", () => {
  assert.equal(layer(html({ background_motif: "stars" })), "");
});

for (const motif of MOTIFS) {
  test(`${motif}: lớp nền mờ, nằm dưới chữ, không chặn chuột`, () => {
    const tag = layer(html({ background_motif: motif }));
    assert.match(tag, new RegExp(`data-motif="${motif}"`));
    assert.match(tag, /aria-hidden="true"/);
    assert.match(tag, /pointer-events:none/);
    assert.match(tag, /z-index:-1/);
    const opacity = Number(/opacity:([\d.]+)/.exec(tag)?.[1]);
    assert.ok(opacity >= 0.05 && opacity <= 0.09, `opacity ${opacity}`);
  });
}

test("bốn họa tiết khác nhau", () => {
  const seen = MOTIFS.map((motif) =>
    html({ background_motif: motif }).replaceAll(motif, "").replace(/opacity:[\d.]+/g, "")
  );
  assert.equal(new Set(seen).size, MOTIFS.length);
});
