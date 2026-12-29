// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import {
  getAddableParts,
  getHiddenTextGroups,
  getInspectorSections,
  INSPECTOR_SECTION_LABELS,
  resolveInspectorSection,
} from "./inspector.ts";

const makeSlide = (fields = {}) => ({
  slide_id: "s1",
  slide_number: 1,
  layout: "bullets",
  title: "Tiêu đề",
  bullets: ["Ý một"],
  left_column: [],
  right_column: [],
  speaker_notes: "Ghi chú",
  narration_script: "",
  grounding_status: "grounded",
  grounding_issues: [],
  teacher_edited: false,
  teacher_reviewed: false,
  narration_edited: false,
  source_section_ids: ["sec_01"],
  source_citations: ["Trang 1"],
  elements: [],
  ...fields,
});

const sectionIds = (slide) => getInspectorSections(slide).map((s) => s.id);

test("bố cục phổ thông có đủ bốn phần và nhãn tiếng Việt", () => {
  const sections = getInspectorSections(makeSlide({ layout: "bullets" }));
  assert.deepEqual(
    sections.map((s) => s.id),
    ["content", "image", "elements", "sources"]
  );
  assert.deepEqual(
    sections.map((s) => s.label),
    [
      INSPECTOR_SECTION_LABELS.content,
      INSPECTOR_SECTION_LABELS.image,
      INSPECTOR_SECTION_LABELS.elements,
      INSPECTOR_SECTION_LABELS.sources,
    ]
  );
  assert.deepEqual(
    sections.map((s) => s.attention),
    [false, false, false, false]
  );
});

test("bố cục title và two_column vẫn có phần hình để báo không có chỗ đặt, không có phần khối", () => {
  for (const layout of ["title", "two_column"]) {
    const s = makeSlide({
      layout,
      grounding_status: "manual",
      source_section_ids: [],
      source_citations: [],
    });
    assert.deepEqual(sectionIds(s), ["content", "image"], layout);
    assert.equal(getInspectorSections(s)[1].attention, false, layout);
  }
});

test("bố cục visual_focus có phần hình nhưng không có phần khối khi chưa có khối", () => {
  const s = makeSlide({ layout: "visual_focus" });
  assert.deepEqual(sectionIds(s), ["content", "image", "sources"]);
});

test("giữ lại phần hình và khối kèm cảnh báo attention khi đổi sang bố cục ẩn chúng", () => {
  const withImage = makeSlide({
    layout: "two_column",
    image_key: "hinh.png",
    elements: [{ type: "key_takeaways", items: ["Ý chính"] }],
  });
  const sections = getInspectorSections(withImage);
  assert.deepEqual(
    sections.map((s) => [s.id, s.attention]),
    [
      ["content", false],
      ["image", true],
      ["elements", true],
      ["sources", false],
    ]
  );

  // Cũng áp dụng cho hình khoa học (figure) và image_url trên bố cục title.
  const withFigure = makeSlide({
    layout: "title",
    figure: { kind: "graph" },
    source_section_ids: [],
    source_citations: [],
    grounding_status: "manual",
  });
  assert.deepEqual(
    getInspectorSections(withFigure).map((s) => [s.id, s.attention]),
    [
      ["content", false],
      ["image", true],
    ]
  );
});

test("phần nguồn bật attention khi cần kiểm tra và tắt khi giáo viên đã xác nhận", () => {
  const unchecked = makeSlide({
    grounding_status: "needs_review",
    teacher_reviewed: false,
    source_section_ids: [],
    source_citations: [],
  });
  const uncheckedSources = getInspectorSections(unchecked).find((s) => s.id === "sources");
  assert.ok(uncheckedSources);
  assert.equal(uncheckedSources.attention, true);

  const reviewed = makeSlide({
    grounding_status: "needs_review",
    teacher_reviewed: true,
    source_section_ids: ["sec_01"],
  });
  const reviewedSources = getInspectorSections(reviewed).find((s) => s.id === "sources");
  assert.ok(reviewedSources);
  assert.equal(reviewedSources.attention, false);
});

test("resolveInspectorSection giữ phần đang chọn nếu còn hợp, không hợp thì về content", () => {
  const imageSplit = makeSlide({ layout: "image_split" });
  const titleOnly = makeSlide({
    layout: "title",
    grounding_status: "manual",
    source_section_ids: [],
    source_citations: [],
  });
  const visualFocus = makeSlide({ layout: "visual_focus" });

  assert.equal(resolveInspectorSection(imageSplit, "image"), "image");
  assert.equal(resolveInspectorSection(imageSplit, "elements"), "elements");
  assert.equal(resolveInspectorSection(titleOnly, "image"), "image");
  assert.equal(resolveInspectorSection(titleOnly, "elements"), "content");
  assert.equal(resolveInspectorSection(titleOnly, "sources"), "content");
  assert.equal(resolveInspectorSection(visualFocus, "elements"), "content");
  assert.equal(resolveInspectorSection(visualFocus, "image"), "image");
  assert.equal(resolveInspectorSection(imageSplit, null), "content");
  assert.equal(resolveInspectorSection(imageSplit, undefined), "content");
});

test("chỉ mời thêm phần chưa có và vẽ được ở bố cục đang chọn", () => {
  assert.deepEqual(getAddableParts(makeSlide({ layout: "title" })), ["subtitle", "callout"]);
  assert.deepEqual(getAddableParts(makeSlide({ layout: "bullets", subtitle: "Phụ" })), [
    "bullets",
    "callout",
    "formula_latex",
  ]);
  assert.deepEqual(getAddableParts(makeSlide({ layout: "two_column", callout: "Nhớ" })), [
    "left_column",
    "right_column",
    "subtitle",
  ]);
  assert.ok(getAddableParts(makeSlide({ layout: "code_walkthrough" })).includes("code_block"));
  assert.ok(!getAddableParts(makeSlide({ formula_latex: "x^2" })).includes("formula_latex"));
});

test("chữ mà bố cục không vẽ ra thì vẫn có ô để sửa", () => {
  const old = { formula_latex: "a^2", code_block: "print(1)" };
  assert.deepEqual(getHiddenTextGroups(makeSlide({ layout: "bullets", ...old })), []);
  assert.deepEqual(getHiddenTextGroups(makeSlide({ layout: "title", ...old })), [
    "bullets",
    "formula",
    "code",
  ]);
  const four = ["1", "2", "3", "4"];
  assert.deepEqual(getHiddenTextGroups(makeSlide({ layout: "visual_focus", bullets: four })), [
    "bullets",
  ]);
  assert.deepEqual(
    getHiddenTextGroups(makeSlide({ layout: "visual_focus", bullets: four.slice(1) })),
    []
  );
});

test("xử lý an toàn dữ liệu cũ thiếu các trường tùy chọn", () => {
  const legacySlide = {
    slide_id: "old-1",
    slide_number: 1,
    layout: "bullets",
    title: "Bài cũ",
    speaker_notes: "",
    narration_script: "",
    grounding_status: "grounded",
    grounding_issues: [],
    teacher_edited: false,
    teacher_reviewed: false,
    narration_edited: false,
  };

  assert.deepEqual(sectionIds(legacySlide), ["content", "image", "elements"]);
  assert.equal(resolveInspectorSection(legacySlide, "sources"), "content");
  assert.deepEqual(getHiddenTextGroups(legacySlide), []);
});
