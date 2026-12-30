// Chạy: node --test apps/web/src/features/create-lecture/pack-choices.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import {
  DEFAULT_ABILITY_LEVEL,
  adjustActivityMinutes,
  apportion,
  applyActivityMinuteStep,
  applyDurationChange,
  applyLessonTypeChange,
  applyPackOptionChange,
  applySubjectChange,
  buildLessonPayload,
  canAdjustActivity,
  choicesToPayload,
  defaultActivityMinutes,
  displayedActivityMinutes,
  optionDisplayValue,
  optionsForLessonType,
  selectedLessonType,
} from "./pack-choices.ts";
import { isConflicted, sameSnapshot } from "../lecture-workspace/lesson-draft.ts";

const PACK_A = {
  id: "pack_a",
  name: "Gói A",
  description: "",
  pedagogical_framework: "",
  competency_standards: [],
  preferred_layouts: [],
  lesson_types: [
    {
      id: "new_lesson",
      label: "Bài mới",
      activities: [
        { id: "open", label: "Mở đầu", role: "opening", time_share: 0.1 },
        { id: "know", label: "Kiến thức mới", role: "knowledge", time_share: 0.4 },
        { id: "prac", label: "Luyện tập", role: "practice", time_share: 0.35 },
        { id: "app", label: "Vận dụng", role: "application", time_share: 0.15 },
      ],
    },
    {
      id: "practice",
      label: "Luyện tập",
      activities: [
        { id: "recall", label: "Nhắc lại", role: "opening", time_share: 0.15 },
        { id: "sample", label: "Chữa mẫu", role: "knowledge", time_share: 0.2 },
        { id: "drill", label: "Luyện dạng", role: "practice", time_share: 0.55 },
        { id: "wrap", label: "Chốt", role: "application", time_share: 0.1 },
      ],
    },
  ],
  options: [
    {
      id: "solution_style",
      label: "Lời giải mẫu",
      kind: "single",
      choices: [
        { value: "step_by_step", label: "Từng bước" },
        { value: "hints", label: "Gợi ý" },
      ],
      default: "step_by_step",
      minimum: null,
      maximum: null,
      lesson_types: [],
    },
    {
      id: "warn_mistakes",
      label: "Nhắc lỗi hay sai",
      kind: "toggle",
      choices: [],
      default: true,
      minimum: null,
      maximum: null,
      lesson_types: ["new_lesson"],
    },
    {
      id: "exercise_count",
      label: "Số bài tập",
      kind: "number",
      choices: [],
      default: null,
      minimum: 0,
      maximum: 20,
      lesson_types: ["new_lesson", "practice"],
    },
  ],
};

const PACK_NO_TYPES = {
  id: "legacy_pack",
  name: "Gói cũ",
  description: "",
  pedagogical_framework: "",
  competency_standards: [],
  preferred_layouts: [],
};

const PACKS = [PACK_A, PACK_NO_TYPES];

const baseState = (overrides = {}) => ({
  subjectPack: "pack_a",
  durationMinutes: 45,
  lessonTypeId: "",
  activityMinutes: {},
  abilityLevel: DEFAULT_ABILITY_LEVEL,
  packOptions: {},
  ...overrides,
});

test("selectedLessonType chọn đúng loại tiết, mặc định loại đầu khi rỗng, null khi gói không có loại tiết", () => {
  assert.equal(selectedLessonType(PACK_A, "")?.id, "new_lesson");
  assert.equal(selectedLessonType(PACK_A, "practice")?.id, "practice");
  assert.equal(selectedLessonType(PACK_A, "unknown"), null);
  assert.equal(selectedLessonType(PACK_NO_TYPES, ""), null);
  assert.equal(selectedLessonType(null, "new_lesson"), null);
});

test("optionsForLessonType lọc đúng tùy chọn chung và tùy chọn theo loại tiết", () => {
  assert.deepEqual(
    optionsForLessonType(PACK_A, "new_lesson").map((o) => o.id),
    ["solution_style", "warn_mistakes", "exercise_count"],
  );
  assert.deepEqual(
    optionsForLessonType(PACK_A, "practice").map((o) => o.id),
    ["solution_style", "exercise_count"],
  );
  assert.deepEqual(optionsForLessonType(PACK_NO_TYPES, ""), []);
});

test("apportion và defaultActivityMinutes luôn có tổng đúng bằng thời lượng tiết", () => {
  const lt = PACK_A.lesson_types[0];
  for (const duration of [5, 7, 15, 35, 45, 50, 90, 240]) {
    const minutes = defaultActivityMinutes(lt, duration);
    const total = Object.values(minutes).reduce((a, b) => a + b, 0);
    assert.equal(total, duration, `tổng phút với thời lượng ${duration} phải đúng bằng ${duration}`);
    for (const value of Object.values(minutes)) {
      assert.ok(Number.isInteger(value) && value >= 0);
    }
  }
  // Khớp kết quả apportion([0.1, 0.4, 0.35, 0.15], 45) của Python: [4, 18, 16, 7]
  assert.deepEqual(apportion([0.1, 0.4, 0.35, 0.15], 45, 0, 45), [4, 18, 16, 7]);
});

test("đổi số phút một hoạt động sẽ bù ở kiến thức mới trước, rồi luyện tập, giữ nguyên tổng", () => {
  const lt = PACK_A.lesson_types[0];
  // Mặc định 45 phút: open=4, know=18, prac=16, app=7
  const plusOpen = adjustActivityMinutes(lt, {}, "open", 1, 45);
  assert.deepEqual(plusOpen, { open: 5, know: 17, prac: 16, app: 7 });

  // Tăng know thì bù ở prac (vì know chính là target)
  const plusKnow = adjustActivityMinutes(lt, plusOpen, "know", 1, 45);
  assert.deepEqual(plusKnow, { open: 5, know: 18, prac: 15, app: 7 });

  // Khi know=0 mà tăng open thì lùi sang bù ở prac
  const zeroKnow = { open: 4, know: 0, prac: 34, app: 7 };
  const fallback = adjustActivityMinutes(lt, zeroKnow, "open", 1, 45);
  assert.deepEqual(fallback, { open: 5, know: 0, prac: 33, app: 7 });

  // Không giảm được dưới 0 và không tăng được khi mọi hoạt động khác đều 0
  assert.equal(canAdjustActivity(lt, { open: 0, know: 45, prac: 0, app: 0 }, "open", -1), false);
  assert.equal(canAdjustActivity(lt, { open: 0, know: 45, prac: 0, app: 0 }, "know", 1), false);
});

test("đổi môn dọn loại tiết, số phút và tùy chọn nhưng giữ nguyên sức học", () => {
  const edited = baseState({
    lessonTypeId: "practice",
    activityMinutes: { recall: 5, sample: 10, drill: 25, wrap: 5 },
    abilityLevel: "advanced",
    packOptions: { solution_style: "hints", exercise_count: 5 },
  });

  const switchedToLegacy = applySubjectChange(edited, "legacy_pack", PACKS);
  assert.equal(switchedToLegacy.subjectPack, "legacy_pack");
  assert.equal(switchedToLegacy.lessonTypeId, "");
  assert.deepEqual(switchedToLegacy.activityMinutes, {});
  assert.deepEqual(switchedToLegacy.packOptions, {});
  assert.equal(switchedToLegacy.abilityLevel, "advanced");

  const switchedBack = applySubjectChange(switchedToLegacy, "pack_a", PACKS);
  assert.equal(switchedBack.lessonTypeId, "new_lesson");
  assert.equal(switchedBack.abilityLevel, "advanced");
});

test("đổi loại tiết xóa số phút đã chỉnh và bỏ tùy chọn không hợp lệ cho loại tiết mới", () => {
  const edited = baseState({
    lessonTypeId: "new_lesson",
    activityMinutes: { open: 5, know: 17, prac: 16, app: 7 },
    packOptions: {
      solution_style: "hints",
      warn_mistakes: false, // chỉ thuộc new_lesson
      exercise_count: 3, // dùng được ở cả practice
    },
  });

  const next = applyLessonTypeChange(edited, "practice", PACK_A);
  assert.equal(next.lessonTypeId, "practice");
  assert.deepEqual(next.activityMinutes, {});
  assert.deepEqual(next.packOptions, { solution_style: "hints", exercise_count: 3 });
});

test("đổi thời lượng chỉ chia lại số phút khi giáo viên đã tự chỉnh", () => {
  const untouched = baseState({ lessonTypeId: "new_lesson", durationMinutes: 45 });
  const untouched90 = applyDurationChange(untouched, 90);
  assert.deepEqual(untouched90.activityMinutes, {});

  const edited = baseState({
    lessonTypeId: "new_lesson",
    durationMinutes: 45,
    activityMinutes: { open: 5, know: 20, prac: 15, app: 5 },
  });
  const edited90 = applyDurationChange(edited, 90);
  assert.deepEqual(edited90.activityMinutes, { open: 10, know: 40, prac: 30, app: 10 });
  assert.equal(
    Object.values(edited90.activityMinutes).reduce((a, b) => a + b, 0),
    90,
  );
});

test("applyPackOptionChange và optionDisplayValue chỉ giữ tùy chọn khác mặc định", () => {
  const optStyle = PACK_A.options[0];
  const optCount = PACK_A.options[2];

  assert.equal(optionDisplayValue(optStyle, {}), "step_by_step");
  assert.equal(optionDisplayValue(optCount, {}), null);

  let state = baseState();
  // Đổi sang giá trị khác mặc định -> lưu và chốt luôn lessonTypeId
  state = applyPackOptionChange(state, optStyle, "hints", PACK_A);
  assert.equal(state.lessonTypeId, "new_lesson");
  assert.deepEqual(state.packOptions, { solution_style: "hints" });

  // Chọn lại đúng mặc định -> xóa khỏi packOptions
  state = applyPackOptionChange(state, optStyle, "step_by_step", PACK_A);
  assert.deepEqual(state.packOptions, {});

  // Số bài tập: đặt số rồi xóa về rỗng (null)
  state = applyPackOptionChange(state, optCount, 4, PACK_A);
  assert.deepEqual(state.packOptions, { exercise_count: 4 });
  state = applyPackOptionChange(state, optCount, null, PACK_A);
  assert.deepEqual(state.packOptions, {});
});

test("choicesToPayload chỉ gửi số phút khi tự chỉnh và chỉ gửi tùy chọn khác mặc định", () => {
  const untouched = baseState({ lessonTypeId: "new_lesson" });
  assert.deepEqual(choicesToPayload(untouched, PACKS), {
    lesson_type_id: "new_lesson",
    activity_minutes: {},
    ability_level: "standard",
    pack_options: {},
  });

  const customized = applyActivityMinuteStep(
    baseState({
      packOptions: { solution_style: "step_by_step", warn_mistakes: false, exercise_count: 4 },
    }),
    "open",
    1,
    PACK_A,
  );
  assert.deepEqual(choicesToPayload(customized, PACKS), {
    lesson_type_id: "new_lesson",
    activity_minutes: { open: 5, know: 17, prac: 16, app: 7 },
    ability_level: "standard",
    pack_options: { warn_mistakes: false, exercise_count: 4 },
  });
});

test("danh sách môn chưa tải hoặc gói đã bị rút: không xóa lựa chọn đang lưu và không gửi đè", () => {
  const savedWithdrawn = baseState({
    subjectPack: "removed_pack",
    lessonTypeId: "old_type",
    activityMinutes: { a: 20, b: 25 },
    abilityLevel: "support",
    packOptions: { flag: true },
  });

  // Danh sách môn chưa tải xong (packs = [])
  const payloadLoading = choicesToPayload(savedWithdrawn, []);
  assert.deepEqual(payloadLoading, { ability_level: "support" });

  // Danh sách môn đã tải nhưng không còn removed_pack
  const payloadWithdrawn = choicesToPayload(savedWithdrawn, PACKS);
  assert.deepEqual(payloadWithdrawn, { ability_level: "support" });

  // Dữ liệu trong state vẫn nguyên vẹn
  assert.equal(savedWithdrawn.lessonTypeId, "old_type");
  assert.deepEqual(savedWithdrawn.activityMinutes, { a: 20, b: 25 });
  assert.deepEqual(savedWithdrawn.packOptions, { flag: true });
});

test("displayedActivityMinutes chia lại khi tổng cũ khác thời lượng hiện tại", () => {
  const lt = PACK_A.lesson_types[0];
  const rescaled = displayedActivityMinutes(
    lt,
    { open: 5, know: 20, prac: 15, app: 5 },
    90,
  );
  assert.deepEqual(rescaled, { open: 10, know: 40, prac: 30, app: 10 });
});

test("so sánh xung đột bản nháp nhận diện thay đổi ở 4 trường mới", () => {
  const makeSnap = (lessonPatch = {}) => ({
    lesson: {
      title: "Bài 1",
      gradeLevel: "Lớp 10",
      durationMinutes: 45,
      minutesTyped: false,
      objectives: "",
      teachingGoals: "",
      subjectPack: "pack_a",
      lessonTypeId: "new_lesson",
      activityMinutes: { open: 5, know: 17, prac: 16, app: 7 },
      abilityLevel: "standard",
      packOptions: { warn_mistakes: false },
      includeImages: true,
      language: "vi",
      renderOptions: {},
      curriculumItemId: null,
      curriculumId: null,
      ...lessonPatch,
    },
    materialId: "mat-1",
    pageStart: 1,
    pageEnd: 5,
  });

  const base = makeSnap();
  const draft = {
    lectureId: "lec-1",
    values: base.lesson,
    base,
    baseVersion: 3,
  };

  assert.equal(sameSnapshot(base, makeSnap()), true);
  assert.equal(isConflicted(draft, makeSnap(), 4), false);
  assert.equal(isConflicted(draft, makeSnap({ lessonTypeId: "practice" }), 4), true);
  assert.equal(isConflicted(draft, makeSnap({ abilityLevel: "advanced" }), 4), true);
  assert.equal(
    isConflicted(draft, makeSnap({ activityMinutes: { open: 6, know: 16, prac: 16, app: 7 } }), 4),
    true,
  );
  assert.equal(isConflicted(draft, makeSnap({ packOptions: {} }), 4), true);
});

test("buildLessonPayload gửi đúng 4 trường mới, teaching_goals và giữ lựa chọn khi gói bị rút", () => {
  const input = {
    title: "  Hàm số bậc hai  ",
    gradeLevel: " Lớp 10 ",
    durationMinutes: 45,
    objectives: "Ý 1\n  \nÝ 2",
    teachingGoals: "  Ví dụ thực tế  ",
    subjectPack: "pack_a",
    lessonTypeId: "new_lesson",
    activityMinutes: { open: 5, know: 17, prac: 16, app: 7 },
    abilityLevel: "advanced",
    packOptions: { solution_style: "step_by_step", warn_mistakes: false },
    includeImages: true,
    language: "vi",
    renderOptions: {
      slide: {
        theme_name: null,
        target_slide_count: null,
        detail_level: "balanced",
        show_citations: true,
      },
      video: {
        voice: "vi-female-1",
        speech_rate: 1,
        resolution: "1080p",
        animation_style: "smooth",
        include_subtitles: true,
      },
    },
    curriculumItemId: null,
  };

  const payload = buildLessonPayload(input, PACKS);
  assert.equal(payload.title, "Hàm số bậc hai");
  assert.equal(payload.grade_level, "Lớp 10");
  assert.deepEqual(payload.objectives, ["Ý 1", "Ý 2"]);
  assert.equal(payload.teaching_goals, "Ví dụ thực tế");
  assert.equal(payload.lesson_type_id, "new_lesson");
  assert.deepEqual(payload.activity_minutes, { open: 5, know: 17, prac: 16, app: 7 });
  assert.equal(payload.ability_level, "advanced");
  assert.deepEqual(payload.pack_options, { warn_mistakes: false });

  // Gói bị rút: không gửi đè lesson_type_id, activity_minutes, pack_options
  const withdrawnPayload = buildLessonPayload({ ...input, subjectPack: "missing_pack" }, PACKS);
  assert.equal("lesson_type_id" in withdrawnPayload, false);
  assert.equal("activity_minutes" in withdrawnPayload, false);
  assert.equal("pack_options" in withdrawnPayload, false);
  assert.equal(withdrawnPayload.ability_level, "advanced");
});
