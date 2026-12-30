// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { fitSlide } from "./fit-slide.ts";

const options = {
  deckTitle: "Bài giảng Toán 10",
  showCitations: true,
  showImagePlaceholder: false,
  reserveSubtitleSpace: false,
};

const fit = (slide) =>
  fitSlide(
    {
      slide_number: 1,
      layout: "bullets",
      title: "Cấu trúc lặp",
      bullets: [],
      left_column: [],
      right_column: [],
      source_citations: [],
      ...slide,
    },
    options
  );

const threeBullets = Array(3).fill("Phương trình bậc hai có nghiệm khi biệt thức không âm");
const codeSlide = (indent) =>
  fit({
    layout: "image_split",
    image_url: "hinh.png",
    bullets: threeBullets,
    code_block: Array(10)
      .fill(indent + "total += values[i] * weight_for_row[i] + bias_term_value")
      .join("\n"),
  });

test("slide ngắn giữ nguyên cỡ chữ", () => {
  const result = fit({ bullets: ["Ôn bài cũ", "Vào bài mới"] });
  assert.equal(result.bodyScale, 1);
  assert.equal(result.tooDense, false);
});

test("thụt đầu dòng của code được tính vào bề rộng", () => {
  assert.equal(codeSlide("").bodyScale, 1);
  assert.ok(codeSlide(" ".repeat(12)).bodyScale < 1);
});

test("một tab rộng bằng bốn dấu cách", () => {
  assert.deepEqual(codeSlide("\t\t\t"), codeSlide(" ".repeat(12)));
});

test("ma trận đứng cạnh nhau không bị cộng số hàng", () => {
  const matrix = String.raw`\begin{pmatrix}1&2&3\\4&5&6\\7&8&9\end{pmatrix}`;
  const result = fit({ formula_latex: `${matrix}${matrix}=${matrix}`, bullets: threeBullets });
  assert.equal(result.bodyScale, 1);
  assert.equal(result.tooDense, false);
});

test("công thức Bayes cạnh hình giữ cỡ chữ lớn nhất", () => {
  const bayes = String.raw`P(A\mid B)=\frac{P(B\mid A)\,P(A)}{P(B\mid A)\,P(A)+P(B\mid \neg A)\,P(\neg A)}`;
  const result = fit({ layout: "image_split", image_url: "hinh.png", formula_latex: bayes });
  assert.equal(result.formulaSize, 34);
});

test("công thức rất dài bị báo là khó đọc", () => {
  const formula = Array.from({ length: 30 }, (_, i) => `a_{${i}}x^{${i}}`).join("+");
  assert.equal(fit({ formula_latex: formula }).tooDense, true);
});

test("code phải thu quá nhỏ bị báo là khó đọc", () => {
  const code = Array(40).fill("total += value").join("\n");
  assert.equal(fit({ code_block: code }).tooDense, true);
});

test("chữ Việt tách dấu (NFD) cho cùng kết quả với chữ ghép (NFC)", () => {
  const text = "Phương trình lượng giác cơ bản và cách giải từng trường hợp ".repeat(3);
  const slide = (form) => ({
    title: text.normalize(form),
    bullets: Array(8).fill(text.normalize(form)),
  });
  assert.deepEqual(fit(slide("NFD")), fit(slide("NFC")));
});

test("công thức xen trong ý được đo theo hình vẽ, không theo mã LaTeX", () => {
  const math = String.raw`$\overrightarrow{AB} \cdot \overrightarrow{AC} = 0$`;
  const drawn = fit({ layout: "summary", bullets: Array(8).fill(`Vì ${math} nên tam giác vuông`.repeat(2)) });
  const raw = fit({ layout: "summary", bullets: Array(8).fill(`Vì ${math.replaceAll("$", "")} nên tam giác vuông`.repeat(2)) });
  assert.ok(drawn.bodyScale >= raw.bodyScale);
});

test("phân số trong ý cần dòng cao hơn chữ thường", () => {
  const item = (text) => fit({ layout: "summary", bullets: Array(8).fill(text) }).bodyScale;
  assert.ok(item(String.raw`Ta có $\frac{1}{2}$`) < item("Ta có 1/2"));
});
