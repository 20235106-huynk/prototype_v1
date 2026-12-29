// Chạy trong apps/e2e: node --test gallery/cs-elements.test.mjs. Không cần trình duyệt.
import assert from "node:assert/strict";
import test from "node:test";
import { loadRenderSlide } from "./build.ts";
import { CS_ELEMENTS } from "./cs-elements.ts";

const renderSlide = await loadRenderSlide();
const html = (element, slide = {}) => renderSlide({ slide: { elements: [element], ...slide } });
const visible = (markup) => markup.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ");
const count = (markup, pattern) => (markup.match(pattern) ?? []).length;

for (const [type, { short }] of Object.entries(CS_ELEMENTS)) {
  test(`${type}: có mặt trên slide, trừ bố cục không còn chỗ`, () => {
    assert.match(html(short), new RegExp(`data-element="${type}"`));
    for (const layout of ["title", "two_column", "visual_focus"]) {
      assert.doesNotMatch(html(short, { layout }), /data-element/, layout);
    }
  });
}

test("code: đánh số từng dòng, chỉ làm mờ dòng không trọng tâm", () => {
  const markup = html(CS_ELEMENTS.code_spotlight.short);
  assert.equal(count(markup, /data-line="/g), 4);
  assert.equal(count(markup, /data-line="[134]"[^>]*data-dim="true"/g), 3);
  assert.doesNotMatch(markup, /data-line="2"[^>]*data-dim="true"/);
  assert.ok(visible(markup).includes("tong.py") && visible(markup).includes("python"));
});

test("code: không có dòng trọng tâm hợp lệ thì không dòng nào bị mờ", () => {
  for (const highlight_lines of [undefined, [], [99]]) {
    const markup = html({ ...CS_ELEMENTS.code_spotlight.short, highlight_lines });
    assert.equal(count(markup, /data-dim="true"/g), 0);
  }
});

test("code: dòng trống cuối file không được đánh số", () => {
  assert.equal(count(html({ type: "code_spotlight", language: "c", code: "a;\nb;\n\n" }), /data-line="/g), 2);
});

test("code và dữ liệu là chữ thường, không đọc dấu đô la, không thành HTML", () => {
  const code = html({ type: "code_spotlight", language: "php", code: "$a = $b; // <b>x</b>" });
  assert.doesNotMatch(code, /class="katex"|<b>x/);
  assert.ok(visible(code).includes("$a = $b;"));
  const trace = html({ type: "io_trace", input: "$5 $6", output: "<i>11</i>" });
  assert.doesNotMatch(trace, /class="katex"|<i>11/);
});

test("vào ra: nhãn mặc định, nhãn riêng, và ô để trống", () => {
  const plain = visible(html(CS_ELEMENTS.io_trace.short));
  assert.ok(plain.includes("Đầu vào") && plain.includes("Đầu ra"));
  const custom = visible(html(CS_ELEMENTS.io_trace.long));
  assert.ok(custom.includes("Dữ liệu nhập từ bàn phím") && !custom.includes("Đầu vào"));
  assert.ok(visible(html({ type: "io_trace", input: "", output: "xong" })).includes("(trống)"));
});

test("sơ đồ: mỗi cạnh nối hai nút kề nhau là một mũi tên có nhãn", () => {
  const markup = html(CS_ELEMENTS.flow_diagram.short);
  assert.equal(count(markup, /data-node="/g), 3);
  assert.equal(count(markup, /data-arrow="/g), 2);
  assert.ok(visible(markup).includes("HTTP") && visible(markup).includes("SQL"));
});

test("sơ đồ: không ghi cạnh nào thì nối lần lượt", () => {
  assert.equal(count(html({ ...CS_ELEMENTS.flow_diagram.short, edges: [] }), /data-arrow="/g), 2);
});

test("sơ đồ: chỉ nối những nút có cạnh", () => {
  const edges = [{ from: "a", to: "b" }];
  assert.equal(count(html({ ...CS_ELEMENTS.flow_diagram.short, edges }), /data-arrow="/g), 1);
});

test("sơ đồ: cạnh nhảy cóc hoặc quay lại ghi thành dòng chữ bên dưới", () => {
  const edges = [
    { from: "a", to: "b" },
    { from: "c", to: "a", label: "trả kết quả" },
  ];
  const text = visible(html({ ...CS_ELEMENTS.flow_diagram.short, edges }));
  assert.match(text, /Cơ sở dữ liệu → Trình duyệt ?: trả kết quả/);
});

test("sơ đồ: cạnh hình thì xếp dọc", () => {
  const { short } = CS_ELEMENTS.flow_diagram;
  assert.match(html(short), /data-direction="horizontal"/);
  assert.match(html({ ...short, direction: "vertical" }), /data-direction="vertical"/);
  const slide = { layout: "image_split", image_url: "data:image/svg+xml,<svg/>" };
  assert.match(html(short, slide), /data-direction="vertical"/);
});

test("độ phức tạp: hai huy hiệu, cột nào trống thì bỏ cả tiêu đề cột", () => {
  const { short } = CS_ELEMENTS.complexity_chips;
  const full = visible(html(short));
  for (const label of ["Thời gian", "O(log n)", "Bộ nhớ", "O(1)", "Ưu điểm", "Đánh đổi"]) {
    assert.ok(full.includes(label), label);
  }
  assert.ok(!visible(html({ ...short, tradeoffs: [] })).includes("Đánh đổi"));
});
