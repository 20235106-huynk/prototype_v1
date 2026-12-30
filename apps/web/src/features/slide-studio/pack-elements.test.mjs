// Chạy: node --test
import assert from "node:assert/strict";
import test from "node:test";
import {
  addItem,
  deckProblem,
  elementProblems,
  removeItem,
  setField,
} from "./element-form.ts";
import { switchSlideLayout } from "./layout-switch.ts";
import { toSaveDeckPayload, toSlideInput } from "./save-payload.ts";
import {
  addToList,
  emptyRule,
  listOf,
  moveLineDown,
  moveLineUp,
  removeFromList,
  replaceLine,
  textLabel,
  writeText,
} from "./slide-text.ts";

function makeSlide(elements) {
  return {
    slide_id: "s-1",
    slide_number: 1,
    layout: "bullets",
    title: "Bài học",
    subtitle: null,
    bloom_level: "understand",
    bullets: ["Ý 1"],
    left_column: [],
    right_column: [],
    formula_latex: null,
    code_block: null,
    code_language: null,
    callout: null,
    image_prompt: null,
    image_hint: null,
    elements,
    speaker_notes: "",
    narration_script: "Lời đọc mẫu",
    teacher_reviewed: false,
    pause_after_sec: null,
    hidden_from_video: false,
  };
}

test("sửa khối của gói và lưu không làm mất trường lạ", () => {
  const original = {
    type: "music.staff",
    title: "Gam Đô trưởng",
    notes: ["C4", "D4"],
    legacy_flag: true,
    extra_meta: { clef: "treble", version: 2 },
  };
  // Mô phỏng editor gói môn trả bản mới giữ trường lạ qua onChange của core.
  const edited = { ...original, title: "Gam Sol trưởng" };
  const slide = makeSlide([edited]);

  const savedSlide = toSlideInput(slide);
  assert.deepEqual(savedSlide.elements, [edited]);
  assert.deepEqual(savedSlide.elements[0].extra_meta, { clef: "treble", version: 2 });
  assert.equal(savedSlide.elements[0].legacy_flag, true);

  const deck = {
    deck_title: "Âm nhạc 6",
    theme: { name: "academic_dark" },
    slides: [slide],
  };
  const payload = toSaveDeckPayload(deck, 3);
  assert.deepEqual(payload.slides[0].elements, [edited]);
});

test("hàm form và slide-text không làm hỏng hoặc mất trường lạ của khối gói môn", () => {
  const packEl = {
    type: "chem.molecule",
    formula: "H2O",
    unknown_nested: { atoms: 3 },
  };

  assert.deepEqual(setField(packEl, "formula", "CO2"), packEl);
  assert.deepEqual(addItem(packEl, "atoms"), packEl);
  assert.deepEqual(removeItem(packEl, "atoms", 0), packEl);
  assert.deepEqual(elementProblems([packEl]), []);

  const slide = makeSlide([packEl]);
  assert.deepEqual(writeText(slide, "elements.0.formula", "CO2").elements[0], packEl);
  assert.equal(listOf(slide, "elements.0.atoms.0"), null);
  assert.equal(emptyRule(slide, "elements.0.formula"), "keep");
  assert.equal(replaceLine(slide, "elements.0.atoms.0", ["a", "b"]), null);
  assert.equal(addToList(slide, "elements.0.atoms.0"), null);
  assert.deepEqual(removeFromList(slide, "elements.0.atoms.0"), slide);
  assert.deepEqual(moveLineUp(slide, "elements.0.atoms.0"), slide);
  assert.deepEqual(moveLineDown(slide, "elements.0.atoms.0"), slide);
  assert.equal(textLabel(slide, "elements.0.formula"), "Chữ trên slide");
});

test("đổi bố cục không ảnh hưởng tới khối của gói môn", () => {
  const packEl = { type: "music.staff", notes: ["C4"], extra: 42 };
  const slide = makeSlide([packEl]);
  const change = switchSlideLayout(slide, "two_column");
  const updated = { ...slide, ...change.after };
  assert.deepEqual(updated.elements, [packEl]);
});

test("elementProblems và deckProblem hỗ trợ kiểm tra lỗi từ module gói môn", () => {
  const packEl = { type: "music.staff", notes: [] };
  const packProblems = (el) =>
    el.type === "music.staff" && el.notes.length === 0
      ? [{ path: "notes", message: "Cần ít nhất 1 nốt nhạc." }]
      : [];

  assert.deepEqual(elementProblems([packEl], packProblems), [
    { index: 0, path: "notes", message: "Cần ít nhất 1 nốt nhạc." },
  ]);

  const deck = {
    deck_title: "Âm nhạc 6",
    theme: { name: "academic_dark" },
    slides: [makeSlide([packEl])],
  };
  const msg = deckProblem(deck, (type) => (type === "music.staff" ? "Khuông nhạc" : type), packProblems);
  assert.equal(msg, 'Slide 1, khối "Khuông nhạc": cần ít nhất 1 nốt nhạc.');
});
