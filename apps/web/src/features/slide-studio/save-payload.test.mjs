// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { toSaveDeckPayload, toSlideInput } from "./save-payload.ts";

const makeSlide = (fields = {}) => ({
  slide_id: "s1",
  slide_number: 1,
  layout: "bullets",
  title: "Tiêu đề",
  subtitle: null,
  bloom_level: "understand",
  bullets: ["Ý 1", "   "],
  left_column: [],
  right_column: [],
  formula_latex: null,
  code_block: null,
  code_language: null,
  callout: null,
  image_prompt: null,
  image_hint: null,
  speaker_notes: "",
  narration_script: "Lời đọc mẫu",
  narration_edited: false,
  grounding_status: "grounded",
  grounding_issues: [],
  teacher_edited: false,
  teacher_reviewed: false,
  source_section_ids: [],
  source_citations: [],
  estimated_duration_sec: 8,
  ...fields,
});

test("toSlideInput gửi đủ pause_after_sec (kể cả 0 và null) và hidden_from_video", () => {
  const zeroPause = toSlideInput(makeSlide({ pause_after_sec: 0, hidden_from_video: true }));
  assert.equal(zeroPause.pause_after_sec, 0);
  assert.equal(zeroPause.hidden_from_video, true);

  const nullPause = toSlideInput(makeSlide({ pause_after_sec: null, hidden_from_video: false }));
  assert.equal(nullPause.pause_after_sec, null);
  assert.equal(nullPause.hidden_from_video, false);

  const omitted = toSlideInput(makeSlide());
  assert.equal(omitted.pause_after_sec, null);
  assert.equal(omitted.hidden_from_video, false);

  const customPause = toSlideInput(makeSlide({ pause_after_sec: 2.5, hidden_from_video: false }));
  assert.equal(customPause.pause_after_sec, 2.5);
  assert.equal(customPause.hidden_from_video, false);
});

test("toSaveDeckPayload giữ đủ pause_after_sec, hidden_from_video và narration_confirmed", () => {
  const deck = {
    deck_title: "Bài học",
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
    slides: [
      makeSlide({ slide_id: "s1", pause_after_sec: 0, hidden_from_video: false }),
      makeSlide({ slide_id: "s2", pause_after_sec: null, hidden_from_video: true }),
    ],
  };

  const payload = toSaveDeckPayload(deck, 7, "s1");
  assert.equal(payload.content_version, 7);
  assert.equal(payload.slides[0].pause_after_sec, 0);
  assert.equal(payload.slides[0].hidden_from_video, false);
  assert.equal(payload.slides[0].narration_confirmed, true);
  assert.equal(payload.slides[1].pause_after_sec, null);
  assert.equal(payload.slides[1].hidden_from_video, true);
  assert.equal(payload.slides[1].narration_confirmed, false);
});
