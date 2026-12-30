// Chạy trong apps/e2e: node --test gallery/stem-elements.test.mjs. Không cần trình duyệt.
import assert from "node:assert/strict";
import test from "node:test";
import { loadRenderSlide } from "./build.ts";
import { STEM_ELEMENTS } from "./stem-elements.ts";

const renderSlide = await loadRenderSlide();
const html = (element, slide = {}) => renderSlide({ slide: { elements: [element], ...slide } });
/** Chữ người xem đọc được, bỏ thẻ HTML và phần MathML ẩn của KaTeX. */
const visible = (markup) =>
  markup
    .replace(/<span class="katex-mathml">.*?<\/math><\/span>/g, "")
    .split(/<[^>]*>/)
    .join("");
const theorem = (fields) => ({ ...STEM_ELEMENTS.theorem_box.short, ...fields });

for (const [type, { short }] of Object.entries(STEM_ELEMENTS)) {
  test(`${type}: có mặt trên slide, công thức được vẽ`, () => {
    const markup = html(short);
    assert.match(markup, new RegExp(`data-element="${type}"`));
    assert.match(markup, /class="katex"/);
    assert.doesNotMatch(visible(markup), /\$/);
  });
  test(`${type}: chỉ có ở bố cục còn chỗ`, () => {
    for (const layout of ["title", "two_column", "visual_focus"]) {
      assert.doesNotMatch(html(short, { layout }), /data-element/, layout);
    }
    for (const layout of ["formula_walkthrough", "code_walkthrough", "image_split", "summary"]) {
      assert.match(html(short, { layout }), /data-element/, layout);
    }
  });
}

test("không có khối thì slide y như cũ", () => {
  assert.equal(
    renderSlide({ slide: { bullets: ["Ý một"], elements: [] } }),
    renderSlide({ slide: { bullets: ["Ý một"] } })
  );
});

test("khối chưa có bản vẽ thì bỏ qua, khối bên cạnh vẫn hiện", () => {
  const markup = renderSlide({
    slide: { elements: [{ type: "khoi_moi_chua_biet", items: ["x"] }, theorem({})] },
  });
  assert.equal(markup.match(/data-element=/g).length, 1);
});

test("nhãn định lý theo loại, giáo viên đặt nhãn riêng thì dùng nhãn riêng", () => {
  const labels = {
    theorem: "Định lý",
    definition: "Định nghĩa",
    corollary: "Hệ quả",
    law: "Định luật",
    lemma: "Bổ đề",
  };
  for (const [kind, label] of Object.entries(labels)) {
    assert.ok(visible(html(theorem({ kind, title: "T" }))).includes(label), kind);
  }
  const custom = visible(html(theorem({ kind: "lemma", label: "Quy tắc", title: "T" })));
  assert.ok(custom.includes("Quy tắc") && !custom.includes("Bổ đề"));
});

test("không có giả thiết thì không ghi nhãn Giả thiết, Kết luận", () => {
  const full = visible(html(theorem({})));
  assert.ok(full.includes("Giả thiết") && full.includes("Kết luận"));
  const bare = visible(html(theorem({ kind: "definition", hypothesis: "" })));
  assert.ok(!bare.includes("Giả thiết") && !bare.includes("Kết luận"));
  assert.ok(bare.includes("Vật thu gia tốc"));
});

test("đơn vị là chữ thường trong ngoặc vuông", () => {
  assert.ok(visible(html(STEM_ELEMENTS.formula_legend.short)).includes("[m/s^2]"));
});

test("các bước được đánh số, trừ bước có nhãn riêng", () => {
  const text = visible(html(STEM_ELEMENTS.step_derivation.long));
  for (const label of ["Bước 1", "Bước 2", "Bước 3", "Xét dấu", "Bước 5"]) {
    assert.ok(text.includes(label), label);
  }
  assert.ok(!text.includes("Bước 4"));
});

test("cảnh báo ghi rõ đâu là lỗi, đâu là cách tránh", () => {
  const text = visible(html(STEM_ELEMENTS.pitfall_alert.short));
  assert.ok(text.includes("Lỗi hay gặp") && text.includes("Cách tránh"));
});

test("chữ của giáo viên không thành HTML", () => {
  const markup = html(theorem({ title: "<img src=x>", conclusion: "<b>đậm</b> $x$" }));
  assert.doesNotMatch(markup, /<img src=x>|<b>đậm/);
});

test("công thức của các bước không chừa khoảng trống như công thức đứng riêng", () => {
  const steps = html(STEM_ELEMENTS.step_derivation.short);
  assert.doesNotMatch(steps, /katex-display/);
  assert.doesNotMatch(steps, /katex-error/);
});

test("khung công thức không cắt chiều dọc, số mũ hiện đủ", () => {
  // overflow-x: hidden kéo theo cắt cả chiều dọc; clip thì không.
  for (const { short } of Object.values(STEM_ELEMENTS)) {
    assert.doesNotMatch(html(short), /overflow(-x)?:hidden[^"]*"[^>]*><(span|div)><span class="katex/);
  }
});

test("chữ thường của slide vẽ được công thức xen giữa câu", () => {
  const cases = [
    { title: "Hàm số $y = x^2$" },
    { subtitle: "Với $a = 1$" },
    { bullets: ["Đỉnh $I(2; -1)$"] },
    { bullets: ["Đỉnh $I(2; -1)$"], layout: "visual_focus" },
    { bullets: ["Đỉnh $I(2; -1)$"], layout: "visual_focus", image_url: "hinh.png" },
    { left_column: ["Cho $a$"], right_column: [], layout: "two_column" },
    { left_column: [], right_column: ["Cho $b$"], layout: "two_column" },
    { callout: "Nhớ $\\Delta = b^2 - 4ac$" },
  ];
  for (const slide of cases) {
    const markup = renderSlide({ slide });
    assert.match(markup, /class="katex"/, JSON.stringify(slide));
    assert.doesNotMatch(visible(markup), /\$/, JSON.stringify(slide));
  }
  assert.match(visible(renderSlide({ slide: { bullets: ["Giá $5 một chiếc"] } })), /Giá \$5 một chiếc/);
});
