// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { createNewSlideId } from "./deck-actions.ts";
import { emptyFrames, shownHint, withHint } from "./image-requests.ts";
import { toSaveDeckPayload } from "./save-payload.ts";

const slide = (id, fields = {}) => ({
  slide_id: id,
  slide_number: 1,
  layout: "bullets",
  title: "Tên " + id,
  bullets: [],
  left_column: [],
  right_column: [],
  narration_script: "",
  image_hint: "Lực kế móc vào khối gỗ",
  image_prompt: "A spring scale pulling a wooden block",
  image_key: null,
  figure: null,
  ...fields,
});
const ids = (slides) => slides.map((s) => s.slide_id);
const unlocked = () => false;

test("ô gợi ý hiện tiếng Việt, không hiện lời nhắc cho model", () => {
  assert.equal(shownHint(slide("s1")), "Lực kế móc vào khối gỗ");
  assert.equal(shownHint(slide("s1", { image_hint: null })), "");
});

test("sửa gợi ý thì bỏ lời nhắc cũ để máy chủ vẽ theo chữ mới", () => {
  const before = slide("s1");
  const after = withHint(before, "Lực kế nằm ngang");

  assert.equal(after.image_hint, "Lực kế nằm ngang");
  assert.equal(after.image_prompt, null);
  assert.equal(after.title, before.title);
  assert.equal(before.image_prompt, "A spring scale pulling a wooden block");
});

test("không sửa gì thì giữ lời nhắc AI đã soạn", () => {
  const before = slide("s1");
  assert.equal(withHint(before, "Lực kế móc vào khối gỗ"), before);
  const noHint = slide("s1", { image_hint: null });
  assert.equal(withHint(noHint, ""), noHint);
});

test("xóa hết gợi ý thì không còn lời nhắc nào", () => {
  const after = withHint(slide("s1"), "");
  assert.equal(after.image_hint, null);
  assert.equal(after.image_prompt, null);
});

test("đang gõ thì giữ nguyên dấu cách", () => {
  assert.equal(withHint(slide("s1"), "Lực kế ").image_hint, "Lực kế ");
});

test("gợi ý đã sửa được gửi khi lưu", () => {
  const deck = {
    deck_title: "Bộ",
    theme: { name: "academic_dark" },
    slides: [withHint(slide("s1"), "Hình mới")],
  };
  const [sent] = toSaveDeckPayload(deck, 3).slides;
  assert.equal(sent.image_hint, "Hình mới");
  assert.equal(sent.image_prompt, null);
});

test("chỉ chọn được khung còn trống", () => {
  const slides = [
    slide("trong"),
    slide("co-hinh", { image_key: "a.png" }),
    slide("co-url", { image_url: "https://x/a.png" }),
    slide("hinh-ve", { figure: { kind: "circuit" } }),
    slide("khong-goi-y", { image_hint: null, image_prompt: null }),
    slide("chi-loi-nhac", { image_hint: null }),
    slide(createNewSlideId()),
    slide("dang-khoa"),
    slide("mo-dau", { layout: "title" }),
    slide("hai-cot", { layout: "two_column" }),
  ];

  assert.deepEqual(ids(emptyFrames(slides, (id) => id === "dang-khoa")), ["trong", "chi-loi-nhac"]);
  assert.deepEqual(emptyFrames([], unlocked), []);
});
