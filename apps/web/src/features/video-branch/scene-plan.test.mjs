// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { sceneDurationSec } from "../../../../../packages/design-system/src/video/timeline.ts";
import {
  DEFAULT_PAUSE_SEC,
  DEFAULT_WORDS_PER_SEC,
  MAX_PAUSE_SEC,
  MIN_SCENE_DURATION_SEC,
  allSlidesHidden,
  buildPreviewDeck,
  canSeekPreviewToSlide,
  estimateSpeechSec,
  formatPauseInput,
  formatSceneDuration,
  mergeSceneAudio,
  parsePauseInput,
  resolveSceneDuration,
  resolveSelectedSlideId,
  sceneBadges,
  shouldSyncSelectionFromPlayback,
  stabilizeAudioUrl,
} from "./scene-plan.ts";

const makeSlide = (number, fields = {}) => ({
  slide_id: `s${number}`,
  slide_number: number,
  layout: "bullets",
  title: `Slide ${number}`,
  bullets: [],
  left_column: [],
  right_column: [],
  speaker_notes: "",
  narration_script: "Một hai ba bốn năm sáu bảy tám chín mười",
  narration_edited: false,
  grounding_status: "grounded",
  grounding_issues: [],
  teacher_edited: false,
  teacher_reviewed: false,
  source_section_ids: [],
  source_citations: [],
  pause_after_sec: null,
  hidden_from_video: false,
  estimated_duration_sec: 8,
  ...fields,
});

const makeDeck = (slides) => ({
  deck_title: "Bài mẫu",
  subject_pack: "stem_math_physics",
  pedagogical_framework: "5E",
  target_audience: "Lớp 10",
  learning_objectives: [],
  theme: {
    name: "modern_light",
    background_color: "#ffffff",
    surface_color: "#f8fafc",
    primary_color: "#1d4ed8",
    accent_color: "#0284c7",
    text_color: "#0f172a",
    muted_text_color: "#475569",
    font_family: "sans-serif",
  },
  slides,
});

test("thời lượng cảnh có giọng khớp sceneDurationSec kể cả nghỉ 0, null và sàn 2 giây", () => {
  assert.equal(DEFAULT_PAUSE_SEC, 0.6);
  assert.equal(MAX_PAUSE_SEC, 5);
  assert.equal(MIN_SCENE_DURATION_SEC, 2);

  const cases = [
    { duration_sec: 4.2, pause_after_sec: null },
    { duration_sec: 4.2, pause_after_sec: 0 },
    { duration_sec: 1.2, pause_after_sec: 0 },
    { duration_sec: 3.15, pause_after_sec: 2.5 },
  ];

  for (const c of cases) {
    const slide = makeSlide(1, {
      pause_after_sec: c.pause_after_sec,
      estimated_duration_sec: 99,
    });
    const audio = {
      slide_id: "s1",
      audio_url: "https://s3.local/bucket/s1.wav?sig=1",
      duration_sec: c.duration_sec,
      captions: null,
    };
    const result = resolveSceneDuration(slide, audio, 1, false);
    assert.deepEqual(result, {
      seconds: sceneDurationSec(c.duration_sec, c.pause_after_sec),
      estimated: false,
    });
  }
});

test("thời lượng cảnh chưa có giọng ước tính theo số từ và tốc độ đọc, bỏ qua estimated_duration_sec", () => {
  const words26 = Array.from({ length: 26 }, (_, i) => `từ${i + 1}`).join(" ");
  const slide = makeSlide(1, {
    narration_script: words26,
    pause_after_sec: null,
    estimated_duration_sec: 8,
  });

  const normalSpeech = estimateSpeechSec(words26, 1);
  assert.equal(normalSpeech, 26 / DEFAULT_WORDS_PER_SEC);

  const normal = resolveSceneDuration(slide, null, 1, false);
  assert.equal(normal.estimated, true);
  assert.equal(normal.seconds, sceneDurationSec(normalSpeech, null));
  assert.notEqual(normal.seconds, 8);

  const faster = resolveSceneDuration(slide, null, 1.3, false);
  assert.equal(faster.estimated, true);
  assert.ok(faster.seconds < normal.seconds);

  const blank = resolveSceneDuration(
    makeSlide(2, { narration_script: "   ", pause_after_sec: 0, estimated_duration_sec: 8 }),
    null,
    1,
    false
  );
  assert.deepEqual(blank, { seconds: 2, estimated: true });
});

test("cảnh có lời đọc đang sửa chưa lưu được tính như chưa có giọng", () => {
  const slide = makeSlide(1, { narration_script: "Một hai ba bốn năm", pause_after_sec: 1 });
  const audio = {
    slide_id: "s1",
    audio_url: "https://s3.local/bucket/s1.wav?sig=1",
    duration_sec: 9.5,
    captions: [{ text: "Cũ", start: 0, end: 9.5 }],
  };

  const result = resolveSceneDuration(slide, audio, 1, true);
  assert.equal(result.estimated, true);
  assert.notEqual(result.seconds, sceneDurationSec(9.5, 1));
});

test("định dạng thời lượng cảnh thêm dấu ~ khi ước tính", () => {
  assert.equal(formatSceneDuration({ seconds: 4.8, estimated: false }), "0:05");
  assert.equal(formatSceneDuration({ seconds: 10.6, estimated: true }), "~0:11");
  assert.equal(formatSceneDuration({ seconds: 65.2, estimated: false }), "1:05");
  assert.equal(formatSceneDuration({ seconds: 2, estimated: true }), "~0:02");
});

test("nhãn trạng thái cảnh phản ánh đủ bốn trạng thái và rỗng khi đã sẵn sàng", () => {
  assert.deepEqual(
    sceneBadges(makeSlide(1, { hidden_from_video: true, narration_script: "" }), {
      staleSlideIds: ["s1"],
      hasAudio: false,
    }),
    [{ kind: "hidden", label: "Đang ẩn" }]
  );

  assert.deepEqual(
    sceneBadges(makeSlide(2, { narration_script: "   " }), {
      staleSlideIds: ["s2"],
      hasAudio: false,
    }),
    [{ kind: "missing_narration", label: "Thiếu lời đọc" }]
  );

  assert.deepEqual(
    sceneBadges(makeSlide(3), {
      staleSlideIds: ["s3"],
      hasAudio: false,
    }),
    [
      { kind: "stale_narration", label: "Lời đọc đã cũ" },
      { kind: "no_audio", label: "Chưa có giọng" },
    ]
  );

  assert.deepEqual(
    sceneBadges(makeSlide(4), {
      staleSlideIds: new Set(["s4"]),
      hasAudio: true,
    }),
    [{ kind: "stale_narration", label: "Lời đọc đã cũ" }]
  );

  assert.deepEqual(
    sceneBadges(makeSlide(5), {
      staleSlideIds: [],
      hasAudio: false,
    }),
    [{ kind: "no_audio", label: "Chưa có giọng" }]
  );

  assert.deepEqual(
    sceneBadges(makeSlide(6), {
      staleSlideIds: [],
      hasAudio: true,
    }),
    []
  );
});

test("giữ URL ký cũ khi đường dẫn file không đổi và đổi sang URL mới khi file đổi", () => {
  const prevUrl = "https://minio.local/lecture-private/lectures/l1/audio/s1-aaa.wav?X-Amz-Signature=111";
  const renewedSameFile =
    "https://minio.local/lecture-private/lectures/l1/audio/s1-aaa.wav?X-Amz-Signature=222";
  const newFile =
    "https://minio.local/lecture-private/lectures/l1/audio/s1-bbb.wav?X-Amz-Signature=333";

  assert.equal(stabilizeAudioUrl(prevUrl, renewedSameFile), prevUrl);
  assert.equal(stabilizeAudioUrl(prevUrl, newFile), newFile);
  assert.equal(stabilizeAudioUrl(prevUrl, null), null);
  assert.equal(stabilizeAudioUrl(null, newFile), newFile);

  const merged = mergeSceneAudio(
    {
      s1: { slide_id: "s1", audio_url: prevUrl, duration_sec: 4, captions: null },
      s2: { slide_id: "s2", audio_url: prevUrl, duration_sec: 3, captions: null },
    },
    [
      { slide_id: "s1", audio_url: renewedSameFile, duration_sec: 4, captions: null },
      { slide_id: "s2", audio_url: newFile, duration_sec: 5, captions: [{ text: "Mới", start: 0, end: 5 }] },
    ]
  );
  assert.equal(merged.s1.audio_url, prevUrl);
  assert.equal(merged.s2.audio_url, newFile);
  assert.equal(merged.s2.duration_sec, 5);
});

test("buildPreviewDeck bỏ cảnh ẩn, đánh số lại, gắn phụ đề API và bỏ giọng ở cảnh đang sửa dở", () => {
  const s1 = makeSlide(1, { pause_after_sec: 0 });
  const s2 = makeSlide(2, { hidden_from_video: true });
  const s3 = makeSlide(3, { pause_after_sec: 1.5, narration_script: "Lời đọc mới chưa lưu" });
  const s4 = makeSlide(4, { narration_script: "Chưa từng nghe thử cảnh này" });
  const deck = makeDeck([s1, s2, s3, s4]);

  const captions1 = [{ text: "Câu 1.", start: 0, end: 3.2 }];
  const audioBySlideId = {
    s1: {
      slide_id: "s1",
      audio_url: "https://s3.local/bucket/s1.wav?sig=1",
      duration_sec: 3.2,
      captions: captions1,
    },
    s3: {
      slide_id: "s3",
      audio_url: "https://s3.local/bucket/s3.wav?sig=1",
      duration_sec: 7.0,
      captions: [{ text: "Lời cũ", start: 0, end: 7.0 }],
    },
  };

  const preview = buildPreviewDeck(deck, audioBySlideId, 1, ["s3"]);
  assert.deepEqual(
    preview.slides.map((s) => ({ id: s.slide_id, num: s.slide_number })),
    [
      { id: "s1", num: 1 },
      { id: "s3", num: 2 },
      { id: "s4", num: 3 },
    ]
  );

  // Cảnh 1 có giọng và đã lưu: dùng URL, captions và thời lượng thật.
  assert.equal(preview.slides[0].audio_url, "https://s3.local/bucket/s1.wav?sig=1");
  assert.deepEqual(preview.slides[0].captions, captions1);
  assert.equal(preview.slides[0].estimated_duration_sec, sceneDurationSec(3.2, 0));

  // Cảnh 3 đang sửa lời đọc chưa lưu: coi như chưa có giọng, xóa audio_url và captions để tự chia phụ đề.
  assert.equal(preview.slides[1].audio_url, null);
  assert.equal(preview.slides[1].captions, null);
  assert.equal(
    preview.slides[1].estimated_duration_sec,
    resolveSceneDuration(s3, audioBySlideId.s3, 1, true).seconds
  );

  // Cảnh 4 chưa có giọng: không tiếng, captions null, ước tính theo lời đọc.
  assert.equal(preview.slides[2].audio_url, null);
  assert.equal(preview.slides[2].captions, null);
  assert.equal(
    preview.slides[2].estimated_duration_sec,
    resolveSceneDuration(s4, null, 1, false).seconds
  );
});

test("ẩn hết slide cho deck xem trước rỗng và allSlidesHidden trả true", () => {
  const slides = [makeSlide(1, { hidden_from_video: true }), makeSlide(2, { hidden_from_video: true })];
  assert.equal(allSlidesHidden(slides), true);
  assert.equal(allSlidesHidden([]), false);
  assert.equal(allSlidesHidden([makeSlide(1)]), false);

  const preview = buildPreviewDeck(makeDeck(slides), {}, 1, []);
  assert.deepEqual(preview.slides, []);
});

test("quy tắc chọn cảnh, đồng bộ khi đang phát và nhảy khung xem trước với cảnh ẩn", () => {
  const slides = [makeSlide(1), makeSlide(2, { hidden_from_video: true }), makeSlide(3)];

  assert.equal(resolveSelectedSlideId(slides, "s2"), "s2");
  assert.equal(resolveSelectedSlideId(slides, "da-xoa"), "s1");
  assert.equal(resolveSelectedSlideId(slides, null), "s1");
  assert.equal(resolveSelectedSlideId([], "s1"), null);

  assert.equal(shouldSyncSelectionFromPlayback(false), true);
  assert.equal(shouldSyncSelectionFromPlayback(true), false);

  assert.equal(canSeekPreviewToSlide(slides[0]), true);
  assert.equal(canSeekPreviewToSlide(slides[1]), false);
  assert.equal(canSeekPreviewToSlide(null), false);
});

test("phân tích và định dạng ô nhập khoảng nghỉ sau khi đọc (0..5 hoặc để trống)", () => {
  assert.deepEqual(parsePauseInput(""), { ok: true, value: null });
  assert.deepEqual(parsePauseInput("   "), { ok: true, value: null });
  assert.deepEqual(parsePauseInput("0"), { ok: true, value: 0 });
  assert.deepEqual(parsePauseInput("0,6"), { ok: true, value: 0.6 });
  assert.deepEqual(parsePauseInput("1.556"), { ok: true, value: 1.56 });
  assert.deepEqual(parsePauseInput("5"), { ok: true, value: 5 });

  assert.equal(parsePauseInput("-0.1").ok, false);
  assert.equal(parsePauseInput("5.1").ok, false);
  assert.equal(parsePauseInput("abc").ok, false);

  assert.equal(formatPauseInput(null), "");
  assert.equal(formatPauseInput(undefined), "");
  assert.equal(formatPauseInput(0), "0");
  assert.equal(formatPauseInput(1.5), "1.5");
});
