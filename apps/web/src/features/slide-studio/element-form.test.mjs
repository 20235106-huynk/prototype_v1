// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import {
  addItem,
  deckProblem,
  ELEMENT_FORMS,
  elementProblems,
  MAX_SLIDE_ELEMENTS,
  newElement,
  removeItem,
  setField,
} from "./element-form.ts";
import { toSaveDeckPayload } from "./save-payload.ts";

const TYPES = Object.keys(ELEMENT_FORMS);
const root = new URL("../../../../../packages/design-system/src/types/elements.ts", import.meta.url);
const source = readFileSync(root, "utf8").replace(/\/\*[\s\S]*?\*\/|\/\/[^\n]*/g, "");
const interfaces = Object.fromEntries(
  [...source.matchAll(/interface (\w+) \{([\s\S]*?)\n\}/g)].map((m) => [m[1], m[2]])
);

/** Các ô của một khối theo kiểu TypeScript: "items.meaning", "options", "correct_index"... */
function declaredPaths(name, prefix = "") {
  return [...interfaces[name].matchAll(/(\w+)\??: ([^;]+);/g)].flatMap(([, field, kind]) => {
    if (field === "type") return [];
    const child = kind.match(/(\w+)\[\]/)?.[1];
    return interfaces[child] ? declaredPaths(child, `${prefix}${field}.`) : [prefix + field];
  });
}

function formPaths(form) {
  return [
    ...form.fields.map((f) => f.path),
    ...form.lists.flatMap((list) =>
      list.fields.map((f) => (f.path ? `${list.path}.${f.path}` : list.path))
    ),
  ];
}

// Do máy quản lý, giáo viên không cần thấy: mã nút và mã mục nguồn.
const NOT_SHOWN = new Set(["nodes.id", "source_section_id"]);

test("có đủ 19 loại và đủ ô như kiểu dữ liệu", () => {
  const declared = Object.fromEntries(
    Object.entries(interfaces)
      .map(([name, body]) => [body.match(/\btype: "(\w+)";/)?.[1], name])
      .filter(([type]) => type)
  );
  assert.equal(TYPES.length, 19);
  assert.deepEqual(TYPES.toSorted(), Object.keys(declared).toSorted());
  for (const type of TYPES) {
    const expected = declaredPaths(declared[type]).filter((path) => !NOT_SHOWN.has(path));
    assert.deepEqual(formPaths(ELEMENT_FORMS[type]).toSorted(), expected.toSorted(), type);
  }
});

test("khối mẫu hợp lệ ngay và mỗi lần tạo là một bản riêng", () => {
  for (const type of TYPES) {
    const element = newElement(type);
    assert.equal(element.type, type);
    assert.deepEqual(elementProblems([element]), [], type);
    for (const list of ELEMENT_FORMS[type].lists) {
      assert.ok(element[list.path].length >= list.min, type);
      assert.notEqual(element[list.path], newElement(type)[list.path]);
    }
  }
});

test("số mục tối thiểu và tối đa khớp máy chủ", () => {
  const limits = Object.fromEntries(
    TYPES.flatMap((type) =>
      ELEMENT_FORMS[type].lists.map((l) => [`${type}.${l.path}`, [l.min, l.max]])
    )
  );
  assert.deepEqual(limits, {
    "formula_legend.items": [1, 8],
    "step_derivation.steps": [1, 8],
    "flow_diagram.nodes": [3, 5],
    "flow_diagram.edges": [0, 10],
    "complexity_chips.pros": [0, 6],
    "complexity_chips.tradeoffs": [0, 6],
    "stat_cards.items": [2, 3],
    "timeline_strip.milestones": [1, 8],
    "cause_effect_matrix.rows": [1, 6],
    "vocab_card.items": [1, 8],
    "grammar_pattern.slots": [1, 8],
    "dialogue_bubbles.turns": [1, 8],
    "error_correction_pair.pairs": [1, 6],
    "objective_list.items": [1, 8],
    "key_takeaways.items": [1, 8],
    "mini_quiz.options": [3, 4],
  });
  assert.equal(MAX_SLIDE_ELEMENTS, 6);
});

test("ô bắt buộc để trống thì chỉ rõ ô nào", () => {
  const vocab = setField(newElement("vocab_card"), "items.0.meaning", "   ");
  const [problem, ...rest] = elementProblems([newElement("mini_quiz"), vocab]);
  assert.deepEqual(rest, []);
  assert.deepEqual([problem.index, problem.path], [1, "items.0.meaning"]);
  assert.match(problem.message, /Nghĩa/);
  assert.match(problem.message, /trống/);

  const quiz = setField(newElement("mini_quiz"), "options.2", "");
  assert.equal(elementProblems([quiz])[0].path, "options.2");
});

test("ô không bắt buộc và ô được phép trống thì không báo", () => {
  const trace = setField(setField(newElement("io_trace"), "input", ""), "output", "");
  const theorem = setField(newElement("theorem_box"), "hypothesis", "");
  const code = setField(newElement("code_spotlight"), "language", "");
  const vocab = setField(newElement("vocab_card"), "items.0.ipa", "");
  assert.deepEqual(elementProblems([trace, theorem, code, vocab]), []);
  assert.equal(trace.input, ""); // máy chủ đòi có trường này
  assert.equal(vocab.items[0].ipa, null);
});

test("chữ quá dài cũng được báo tên ô trước khi gửi", () => {
  const long = setField(newElement("vocab_card"), "items.0.term", "a".repeat(161));
  assert.match(elementProblems([long])[0].message, /160/);
  const ok = setField(newElement("vocab_card"), "items.0.meaning", "a".repeat(600));
  assert.deepEqual(elementProblems([ok]), []);
});

test("sửa một ô không đổi khối cũ", () => {
  const before = newElement("timeline_strip");
  const copy = structuredClone(before);
  const after = setField(before, "milestones.0.title", "Mốc mới");
  assert.equal(after.milestones[0].title, "Mốc mới");
  assert.deepEqual(before, copy);
});

test("thêm và xóa mục tôn trọng giới hạn", () => {
  let quiz = newElement("mini_quiz");
  while (quiz.options.length < 4) quiz = addItem(quiz, "options");
  assert.equal(addItem(quiz, "options").options.length, 4);
  while (quiz.options.length > 3) quiz = removeItem(quiz, "options", 0);
  assert.equal(removeItem(quiz, "options", 0).options.length, 3);
});

test("xóa đáp án thì đáp án đúng vẫn chỉ đúng chỗ", () => {
  const quiz = { ...newElement("mini_quiz"), options: ["a", "b", "c", "d"], correct_index: 2 };
  assert.equal(removeItem(quiz, "options", 0).correct_index, 1);
  assert.equal(removeItem(quiz, "options", 3).correct_index, 2);
  const lost = removeItem(quiz, "options", 2);
  assert.ok(lost.correct_index >= 0 && lost.correct_index < 3);
});

test("sơ đồ: nút mới có mã riêng, xóa nút thì xóa mũi tên của nó", () => {
  const nodes = ["a", "b", "c"].map((id) => ({ id, label: id }));
  const edges = [{ from: "a", to: "b" }, { from: "b", to: "c" }, { from: "a", to: "c" }];
  const flow = { type: "flow_diagram", nodes, edges };
  const more = addItem(flow, "nodes");
  assert.equal(new Set(more.nodes.map((n) => n.id)).size, 4);
  assert.ok(more.nodes[3].id);
  const less = removeItem(more, "nodes", 1);
  assert.deepEqual(less.edges, [{ from: "a", to: "c" }]);
  const linked = addItem(flow, "edges");
  const ids = new Set(nodes.map((n) => n.id));
  assert.ok(ids.has(linked.edges[3].from) && ids.has(linked.edges[3].to));
});

const slide = (number, elements) => ({
  slide_id: `s${number}`,
  slide_number: number,
  title: "Bài",
  bullets: [],
  left_column: [],
  right_column: [],
  narration_script: "",
  elements,
});
const deck = (...slides) => ({ deck_title: "Bộ", theme: { name: "academic_dark" }, slides });

test("câu báo của cả bộ nêu số slide, tên khối và tên ô", () => {
  const bad = setField(newElement("key_takeaways"), "items.0", "");
  const message = deckProblem(deck(slide(1, []), slide(2, [bad])), () => "Tóm tắt ghi nhớ");
  assert.match(message, /Slide 2/);
  assert.match(message, /Tóm tắt ghi nhớ/);
  assert.match(message, /Ý 1/);
  assert.match(message, /trống/);
  assert.equal(deckProblem(deck(slide(1, [newElement("key_takeaways")]), slide(2)), String), null);
});

test("rời trang khi khối còn ô trống: chữ khác vẫn lưu, khối giữ bản cũ trên máy chủ", () => {
  const bad = setField(newElement("key_takeaways"), "items.0", "");
  const good = newElement("mini_quiz");
  const { slides } = toSaveDeckPayload(deck(slide(1, [bad]), slide(2, [good]), slide(3, [])), 1);
  assert.equal(slides[0].elements, undefined);
  assert.deepEqual(slides[1].elements, [good]);
  assert.deepEqual(slides[2].elements, []);
});
