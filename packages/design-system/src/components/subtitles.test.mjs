import assert from "node:assert/strict";
import test from "node:test";
import { displayText, splitSubtitleChunks, subtitleAt, subtitleCues } from "./subtitles.ts";

const HELLO = { text: "Xin chào các em.", start: 0, end: 1.2 };
const LESSON = { text: "Hôm nay ta học quang hợp.", start: 1.7, end: 3.9 };
const LONG =
  "Trong pha sáng, năng lượng ánh sáng được diệp lục hấp thụ rồi chuyển thành năng lượng hóa học tích lũy trong ATP và NADPH.";

function slide(fields) {
  return { narration_script: "", captions: null, ...fields };
}

test("phụ đề đổi đúng lúc câu mới bắt đầu", () => {
  const cues = subtitleCues(slide({ captions: [HELLO, LESSON] }), 4.5);
  assert.deepEqual(cues, [
    { text: HELLO.text, start: 0 },
    { text: LESSON.text, start: 1.7 },
  ]);
  assert.equal(subtitleAt(cues, 0), HELLO.text);
  assert.equal(subtitleAt(cues, 1.5), HELLO.text); // giữ qua khoảng nghỉ, không nhấp nháy
  assert.equal(subtitleAt(cues, 1.7), LESSON.text);
  assert.equal(subtitleAt(cues, 4.4), LESSON.text);
});

test("trước câu đầu tiên thì hiện sẵn câu đầu", () => {
  const cues = subtitleCues(slide({ captions: [{ ...HELLO, start: 0.4 }, LESSON] }), 4.5);
  assert.equal(subtitleAt(cues, 0), HELLO.text);
});

test("câu dài được chia dòng ngay trong thời gian của câu đó", () => {
  const cues = subtitleCues(
    slide({ captions: [{ text: LONG, start: 2, end: 8 }, { ...LESSON, start: 8.5, end: 10 }] }),
    11
  );
  const lines = cues.slice(0, -1);
  assert.ok(lines.length >= 2);
  assert.equal(lines.map((cue) => cue.text).join(" "), LONG);
  assert.ok(lines.every((cue) => cue.text.length <= 95));
  assert.equal(lines[0].start, 2);
  // Dòng dài đứng lâu hơn dòng ngắn: dòng đầu chiếm phần thời gian theo số ký tự.
  const total = lines.reduce((sum, cue) => sum + cue.text.length, 0);
  assert.ok(Math.abs(lines[1].start - (2 + (6 * lines[0].text.length) / total)) < 0.01);
  assert.ok(lines.every((cue) => cue.start < 8));
  assert.equal(cues.at(-1).start, 8.5);
});

test("không có mốc thời gian thì chia đều như trước", () => {
  const narration_script = "Câu một. Câu hai. Câu ba. Câu bốn.";
  for (const captions of [undefined, null, []]) {
    const cues = subtitleCues(slide({ narration_script, captions }), 8);
    assert.deepEqual(cues, [
      { text: "Câu một.", start: 0 },
      { text: "Câu hai.", start: 2 },
      { text: "Câu ba.", start: 4 },
      { text: "Câu bốn.", start: 6 },
    ]);
  }
});

test("không có lời đọc thì không có phụ đề", () => {
  const cues = subtitleCues(slide({}), 5);
  assert.deepEqual(cues, []);
  assert.equal(subtitleAt(cues, 1), null);
});

test("phụ đề là chữ chuẩn, chỉ bỏ dấu Markdown đi theo cặp", () => {
  const same = [
    "Hiệu suất tăng 20% khi x ≥ 5.",
    "a² + b² = c², 6CO₂ + 6H₂O",
    "2**3 = 8 và 4 ** 2",
    "biến snake_case và a__b__c",
    "ngôn ngữ C# và Python",
  ];
  for (const text of same) assert.equal(displayText(text), text);
  assert.equal(displayText("**Quang hợp** cần 20% ánh sáng."), "Quang hợp cần 20% ánh sáng.");
  assert.equal(displayText("Gọi `print(x)` rồi __dừng__ lại, (**nhé**)."), "Gọi print(x) rồi dừng lại, (nhé).");

  const marked = { text: "**Quang hợp** cần ánh sáng.", start: 0, end: 2 };
  assert.equal(subtitleCues(slide({ captions: [marked] }), 3)[0].text, "Quang hợp cần ánh sáng.");
  // Dấu ôm cả hai câu: bỏ trước khi chia dòng thì không còn sót nửa cặp.
  const cues = subtitleCues(slide({ narration_script: "**Câu một. Câu hai.**" }), 4);
  assert.deepEqual(cues.map((cue) => cue.text), ["Câu một.", "Câu hai."]);
});

test("cách chia dòng không đổi", () => {
  assert.deepEqual(splitSubtitleChunks(""), []);
  assert.deepEqual(splitSubtitleChunks(" Một. Hai!\nBa? "), ["Một.", "Hai!", "Ba?"]);
  assert.equal(splitSubtitleChunks(LONG).join(" "), LONG);
});
