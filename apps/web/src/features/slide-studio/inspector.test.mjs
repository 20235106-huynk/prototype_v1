// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import {
  getContentFieldGroups,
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

test("getContentFieldGroups chọn đúng nhóm ô theo từng bố cục", () => {
  assert.deepEqual(
    getContentFieldGroups(makeSlide({ layout: "title", bullets: [] })),
    ["basics", "bullets", "callout", "notes"]
  );
  assert.deepEqual(
    getContentFieldGroups(makeSlide({ layout: "bullets" })),
    ["basics", "bullets", "callout", "notes"]
  );
  assert.deepEqual(
    getContentFieldGroups(makeSlide({ layout: "two_column" })),
    ["basics", "columns", "callout", "notes"]
  );
  assert.deepEqual(
    getContentFieldGroups(makeSlide({ layout: "image_split" })),
    ["basics", "bullets", "callout", "notes"]
  );
  assert.deepEqual(
    getContentFieldGroups(makeSlide({ layout: "visual_focus" })),
    ["basics", "bullets", "callout", "notes"]
  );
  assert.deepEqual(
    getContentFieldGroups(makeSlide({ layout: "formula_walkthrough" })),
    ["basics", "bullets", "formula", "callout", "notes"]
  );
  assert.deepEqual(
    getContentFieldGroups(makeSlide({ layout: "code_walkthrough" })),
    ["basics", "bullets", "code", "callout", "notes"]
  );
  assert.deepEqual(
    getContentFieldGroups(makeSlide({ layout: "summary" })),
    ["basics", "bullets", "callout", "notes"]
  );
});

test("getContentFieldGroups giữ nhóm ô cho dữ liệu cũ khi đổi bố cục", () => {
  // Slide title nhưng còn ý cũ từ trước khi đổi bố cục.
  assert.deepEqual(
    getContentFieldGroups(makeSlide({ layout: "title", bullets: ["Ý cũ"] })),
    ["basics", "bullets", "callout", "notes"]
  );
  // Slide bullets nhưng đã có công thức và đoạn mã.
  assert.deepEqual(
    getContentFieldGroups(
      makeSlide({
        layout: "bullets",
        formula_latex: "a^2 + b^2 = c^2",
        code_block: "print(1)",
      })
    ),
    ["basics", "bullets", "formula", "code", "callout", "notes"]
  );
  // Xóa hết ý thì ô vẫn còn để gõ tiếp; công thức, mã chỉ có khoảng trắng thì không hiện ô.
  assert.deepEqual(
    getContentFieldGroups(
      makeSlide({
        layout: "title",
        bullets: ["   ", ""],
        formula_latex: "   ",
        code_block: "  ",
      })
    ),
    ["basics", "bullets", "callout", "notes"]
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
  assert.deepEqual(getContentFieldGroups(legacySlide), [
    "basics",
    "bullets",
    "callout",
    "notes",
  ]);
});
