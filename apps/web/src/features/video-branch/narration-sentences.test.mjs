// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import {
  editorSpans,
  locateSpans,
  replaceSpan,
  sentenceStates,
  splitSpans,
} from "./narration-sentences.ts";

const texts = (script, spans = splitSpans(script)) =>
  spans.map(({ start, end }) => script.slice(start, end).split(/\s+/).join(" "));

// Cùng các ca với test_split_sentences trong apps/api/tests/test_captions.py.
for (const [script, expected] of [
  [
    "**Quang hợp** cần ánh sáng mặt trời. Khi x >= 5 thì phản ứng diễn ra nhanh hơn.",
    ["**Quang hợp** cần ánh sáng mặt trời.", "Khi x >= 5 thì phản ứng diễn ra nhanh hơn."],
  ],
  [
    "TP. Hồ Chí Minh có rất nhiều cây xanh. GS. Nguyễn Văn An nghiên cứu về quang hợp.",
    ["TP. Hồ Chí Minh có rất nhiều cây xanh.", "GS. Nguyễn Văn An nghiên cứu về quang hợp."],
  ],
  [
    "1. Lá cây hấp thụ ánh sáng mặt trời.\n2. Rễ cây hút nước và muối khoáng từ đất.",
    ["1. Lá cây hấp thụ ánh sáng mặt trời.", "2. Rễ cây hút nước và muối khoáng từ đất."],
  ],
  ["Số pi xấp xỉ 3.14 và được dùng rất nhiều.", ["Số pi xấp xỉ 3.14 và được dùng rất nhiều."]],
  [
    "Chào các em! Hôm nay chúng ta học về quang hợp ở thực vật.",
    ["Chào các em! Hôm nay chúng ta học về quang hợp ở thực vật."],
  ],
  [
    "Vì sao lá cây lại có màu xanh như vậy? Em nào biết?",
    ["Vì sao lá cây lại có màu xanh như vậy? Em nào biết?"],
  ],
  ["Một. Hai. Ba.", ["Một. Hai. Ba."]],
  ["Lời đọc không có dấu chấm", ["Lời đọc không có dấu chấm"]],
  ["  \n ", []],
]) {
  test(`chia câu giống máy chủ: ${JSON.stringify(script)}`, () => {
    assert.deepEqual(texts(script), expected);
  });
}

const A = "Quang hợp diễn ra trong lục lạp của tế bào lá.";
const B = "Ánh sáng được sắc tố diệp lục hấp thụ rất nhanh.";
const voice = (text, audio_url = "https://s3.local/a.wav") => ({ text, audio_url, start: 0, end: 2 });

test("locateSpans theo cách chia của máy chủ, bỏ qua khác biệt khoảng trắng", () => {
  const script = `${A}\n\n${B}`;
  assert.deepEqual(texts(script, locateSpans(script, [`${A} ${B}`])), [`${A} ${B}`]);
  assert.equal(locateSpans(script, [A]), null);
  assert.equal(locateSpans(script, [B, A]), null);
  assert.equal(locateSpans(script, []), null);
});

test("editorSpans luôn có một dòng để gõ", () => {
  assert.deepEqual(editorSpans("", []), [{ start: 0, end: 0 }]);
});

test("replaceSpan chỉ đổi câu được sửa và giữ chữ ngăn cách", () => {
  const script = `${A}\n${B}`;
  const next = replaceSpan(script, splitSpans(script), 0, "Câu mới dài hơn ba mươi ký tự một chút.");
  assert.equal(next.script, `Câu mới dài hơn ba mươi ký tự một chút.\n${B}`);
  assert.deepEqual(texts(next.script, next.spans), ["Câu mới dài hơn ba mươi ký tự một chút.", B]);
});

test("sentenceStates: câu giữ nguyên còn giọng, câu vừa sửa thì chưa có", () => {
  const saved = [voice(A), voice(B)];
  const edited = B.replace("rất nhanh", "từ từ");
  assert.deepEqual(
    sentenceStates(`${A} ${edited}`, saved).map((item) => [item.text, item.audio !== null]),
    [
      [A, true],
      [edited, false],
    ]
  );
  assert.deepEqual(
    sentenceStates(A, [voice(A, null)]).map((item) => item.audio),
    [null]
  );
  assert.deepEqual(sentenceStates("  ", saved), []);
});
