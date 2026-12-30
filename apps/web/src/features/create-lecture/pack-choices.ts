/**
 * Hàm thuần xử lý lựa chọn theo gói môn học: loại tiết, chia thời gian hoạt động,
 * sức học và tùy chọn riêng. Khớp quy tắc kiểm tra ở apps/api/app/domains/lectures/pack_choices.py.
 */
import type {
  AbilityLevel,
  CreateLecturePayload,
  PackActivity,
  PackLessonType,
  PackOption,
  PackOptionValue,
  RenderOptions,
  SubjectPackInfo,
} from "@lecture/design-system";

export const DEFAULT_ABILITY_LEVEL: AbilityLevel = "standard";

export const ABILITY_LEVELS: readonly { value: AbilityLevel; label: string }[] = [
  { value: "support", label: "Cần củng cố" },
  { value: "standard", label: "Đại trà" },
  { value: "advanced", label: "Khá giỏi" },
];

export interface PackChoiceState {
  subjectPack: string;
  durationMinutes: number;
  lessonTypeId: string;
  activityMinutes: Record<string, number>;
  abilityLevel: AbilityLevel;
  packOptions: Record<string, PackOptionValue>;
}

/** Tìm gói môn học theo mã. Trả null nếu danh sách chưa tải hoặc gói đã bị rút. */
export function findPack(
  packs: readonly SubjectPackInfo[],
  packId: string
): SubjectPackInfo | null {
  return packs.find((pack) => pack.id === packId) ?? null;
}

/** Danh sách loại tiết của gói; gói cũ không có loại tiết thì trả mảng rỗng. */
export function packLessonTypes(pack: SubjectPackInfo | null): readonly PackLessonType[] {
  return pack?.lesson_types ?? [];
}

/** Tìm đúng loại tiết theo mã trong gói. Không thấy thì trả null. */
export function findLessonType(
  pack: SubjectPackInfo | null,
  lessonTypeId: string
): PackLessonType | null {
  if (!pack || !lessonTypeId) return null;
  return packLessonTypes(pack).find((item) => item.id === lessonTypeId) ?? null;
}

/**
 * Loại tiết đang hiển thị cho giáo viên:
 * - Nếu đã có mã loại tiết hợp lệ thì dùng loại tiết đó.
 * - Nếu chưa chọn (rỗng) và gói có loại tiết thì hiện loại tiết đầu tiên làm mặc định.
 * - Nếu mã loại tiết cũ không còn trong gói thì trả null để không tự ghi đè dữ liệu cũ.
 */
export function selectedLessonType(
  pack: SubjectPackInfo | null,
  lessonTypeId: string
): PackLessonType | null {
  const types = packLessonTypes(pack);
  if (types.length === 0) return null;
  if (!lessonTypeId) return types[0];
  return types.find((item) => item.id === lessonTypeId) ?? null;
}

/** Các tùy chọn riêng áp dụng cho loại tiết đang xem. Khớp SubjectManifest.options_for. */
export function optionsForLessonType(
  pack: SubjectPackInfo | null,
  lessonTypeId: string
): PackOption[] {
  if (!pack?.options || pack.options.length === 0) return [];
  const activeId = selectedLessonType(pack, lessonTypeId)?.id ?? lessonTypeId;
  return pack.options.filter(
    (option) => option.lesson_types.length === 0 || option.lesson_types.includes(activeId)
  );
}

/** Kiểm tra giá trị có hợp lệ với định nghĩa tùy chọn không. Khớp PackOption.accepts. */
export function optionAccepts(option: PackOption, value: unknown): value is PackOptionValue {
  if (option.kind === "toggle") return typeof value === "boolean";
  if (option.kind === "single") {
    return typeof value === "string" && option.choices.some((choice) => choice.value === value);
  }
  if (typeof value !== "number" || !Number.isInteger(value)) return false;
  if (option.minimum !== null && value < option.minimum) return false;
  if (option.maximum !== null && value > option.maximum) return false;
  return true;
}

/** Giá trị hiển thị cho một tùy chọn: ưu tiên giá trị giáo viên đã chọn, không thì lấy mặc định. */
export function optionDisplayValue(
  option: PackOption,
  savedOptions: Readonly<Record<string, PackOptionValue>>
): PackOptionValue | null {
  if (Object.prototype.hasOwnProperty.call(savedOptions, option.id)) {
    return savedOptions[option.id];
  }
  return option.default;
}

/**
 * Chia `total` thành các số nguyên theo tỷ lệ `weights`, mỗi phần nằm trong [low, high].
 * Tổng kết quả luôn đúng bằng `total` (khớp `apportion` ở outline_rules.py).
 */
export function apportion(
  weights: readonly number[],
  total: number,
  low = 0,
  high = total
): number[] {
  if (weights.length === 0) return [];
  const safeTotal = Math.max(low * weights.length, Math.min(high * weights.length, Math.trunc(total)));
  const rawSum = weights.reduce((sum, w) => sum + w, 0);
  const effective = rawSum > 0 ? weights : weights.map(() => 1);
  const weightSum = effective.reduce((sum, w) => sum + w, 0);
  const shares = effective.map((w) => (w * safeTotal) / weightSum);
  const counts = shares.map((share) => Math.min(high, Math.max(low, Math.trunc(share))));

  let currentSum = counts.reduce((sum, c) => sum + c, 0);
  while (currentSum < safeTotal) {
    let bestIndex = -1;
    let bestDiff = -Infinity;
    for (let i = 0; i < counts.length; i++) {
      if (counts[i] < high) {
        const diff = shares[i] - counts[i];
        if (diff > bestDiff) {
          bestDiff = diff;
          bestIndex = i;
        }
      }
    }
    if (bestIndex === -1) break;
    counts[bestIndex] += 1;
    currentSum += 1;
  }
  while (currentSum > safeTotal) {
    let bestIndex = -1;
    let bestDiff = -Infinity;
    for (let i = 0; i < counts.length; i++) {
      if (counts[i] > low) {
        const diff = counts[i] - shares[i];
        if (diff > bestDiff) {
          bestDiff = diff;
          bestIndex = i;
        }
      }
    }
    if (bestIndex === -1) break;
    counts[bestIndex] -= 1;
    currentSum -= 1;
  }
  return counts;
}

/** Chia thời lượng tiết thành số phút mặc định cho từng hoạt động theo time_share. */
export function defaultActivityMinutes(
  lessonType: PackLessonType,
  durationMinutes: number
): Record<string, number> {
  const safeDuration = Math.max(0, Math.round(durationMinutes));
  const weights = lessonType.activities.map((activity) => activity.time_share);
  const counts = apportion(weights, safeDuration, 0, safeDuration);
  const result: Record<string, number> = {};
  lessonType.activities.forEach((activity, index) => {
    result[activity.id] = counts[index];
  });
  return result;
}

/** Chia lại số phút đã chỉnh theo tỷ lệ cũ khi đổi thời lượng tiết. Khớp _rescale_minutes. */
export function rescaleActivityMinutes(
  existing: Readonly<Record<string, number>>,
  durationMinutes: number
): Record<string, number> {
  const keys = Object.keys(existing);
  if (keys.length === 0) return {};
  const safeDuration = Math.max(0, Math.round(durationMinutes));
  const weights = keys.map((key) => Math.max(0, existing[key] ?? 0));
  const scaled = apportion(weights, safeDuration, 0, safeDuration);
  const result: Record<string, number> = {};
  keys.forEach((key, index) => {
    result[key] = scaled[index];
  });
  return result;
}

/**
 * Số phút hiển thị cho từng hoạt động của loại tiết:
 * - Chưa chỉnh tay thì chia theo tỷ lệ mặc định của loại tiết.
 * - Đã chỉnh tay thì giữ đúng số đã chỉnh (tự chia lại nếu tổng chưa khớp thời lượng).
 */
export function displayedActivityMinutes(
  lessonType: PackLessonType,
  savedMinutes: Readonly<Record<string, number>>,
  durationMinutes: number
): Record<string, number> {
  const safeDuration = Math.max(0, Math.round(durationMinutes));
  const validIds = new Set(lessonType.activities.map((a) => a.id));
  const savedKeys = Object.keys(savedMinutes);
  const hasSaved =
    savedKeys.length > 0 &&
    savedKeys.every(
      (key) => validIds.has(key) && Number.isInteger(savedMinutes[key]) && savedMinutes[key] >= 0
    );

  if (!hasSaved) return defaultActivityMinutes(lessonType, safeDuration);

  const full: Record<string, number> = {};
  let sum = 0;
  for (const activity of lessonType.activities) {
    const value = savedMinutes[activity.id] ?? 0;
    full[activity.id] = value;
    sum += value;
  }
  return sum === safeDuration ? full : rescaleActivityMinutes(full, safeDuration);
}

/** Thứ tự ưu tiên hoạt động để bù phút: Kiến thức mới (knowledge) -> Luyện tập (practice) -> phần còn lại. */
function compensatorOrder(activities: readonly PackActivity[], targetIndex: number): number[] {
  const indices: number[] = [];
  for (let i = 0; i < activities.length; i++) {
    if (i !== targetIndex && activities[i].role === "knowledge") indices.push(i);
  }
  for (let i = 0; i < activities.length; i++) {
    if (i !== targetIndex && activities[i].role === "practice") indices.push(i);
  }
  for (let i = 0; i < activities.length; i++) {
    if (
      i !== targetIndex &&
      activities[i].role !== "knowledge" &&
      activities[i].role !== "practice"
    ) {
      indices.push(i);
    }
  }
  return indices;
}

/** Tìm hoạt động để bù khi thay đổi `delta` phút ở hoạt động `targetIndex`. Trả -1 nếu không bù được. */
export function findCompensatorIndex(
  activities: readonly PackActivity[],
  minutes: Readonly<Record<string, number>>,
  targetIndex: number,
  delta: number
): number {
  if (activities.length < 2 || delta === 0) return -1;
  const order = compensatorOrder(activities, targetIndex);
  if (delta < 0) {
    // Bớt phút ở target -> cộng vào hoạt động ưu tiên đầu tiên.
    return order[0] ?? -1;
  }
  // Thêm phút ở target -> tìm hoạt động ưu tiên có đủ phút để trừ.
  for (const index of order) {
    const id = activities[index].id;
    if ((minutes[id] ?? 0) >= delta) return index;
  }
  return -1;
}

/** Có tăng/giảm được `delta` phút cho hoạt động `activityId` mà vẫn giữ tổng bằng thời lượng không. */
export function canAdjustActivity(
  lessonType: PackLessonType,
  minutes: Readonly<Record<string, number>>,
  activityId: string,
  delta: number
): boolean {
  const index = lessonType.activities.findIndex((a) => a.id === activityId);
  if (index === -1 || delta === 0) return false;
  const current = minutes[activityId] ?? 0;
  if (current + delta < 0) return false;
  return findCompensatorIndex(lessonType.activities, minutes, index, delta) !== -1;
}

/**
 * Tăng hoặc giảm `delta` phút cho một hoạt động và bù ngược lại ở hoạt động khác.
 * Tổng số phút luôn giữ nguyên bằng `durationMinutes`. Trả null nếu không đổi được.
 */
export function adjustActivityMinutes(
  lessonType: PackLessonType,
  savedMinutes: Readonly<Record<string, number>>,
  activityId: string,
  delta: number,
  durationMinutes: number
): Record<string, number> | null {
  const current = displayedActivityMinutes(lessonType, savedMinutes, durationMinutes);
  const targetIndex = lessonType.activities.findIndex((a) => a.id === activityId);
  if (targetIndex === -1 || delta === 0) return null;
  if ((current[activityId] ?? 0) + delta < 0) return null;
  const compIndex = findCompensatorIndex(lessonType.activities, current, targetIndex, delta);
  if (compIndex === -1) return null;

  const compId = lessonType.activities[compIndex].id;
  return {
    ...current,
    [activityId]: current[activityId] + delta,
    [compId]: current[compId] - delta,
  };
}

/** Lọc bỏ các tùy chọn không thuộc loại tiết hoặc trùng giá trị mặc định. */
export function filterPackOptions(
  pack: SubjectPackInfo | null,
  lessonTypeId: string,
  options: Readonly<Record<string, PackOptionValue>>
): Record<string, PackOptionValue> {
  if (!pack) return { ...options };
  const allowed = new Map(
    optionsForLessonType(pack, lessonTypeId).map((option) => [option.id, option])
  );
  const cleaned: Record<string, PackOptionValue> = {};
  for (const [key, value] of Object.entries(options)) {
    const option = allowed.get(key);
    if (!option || !optionAccepts(option, value)) continue;
    if (value === option.default) continue;
    cleaned[key] = value;
  }
  return cleaned;
}

/**
 * Dọn lựa chọn khi đổi môn học:
 * - Đặt loại tiết mặc định của môn mới (nếu có), xóa số phút đã chỉnh và tùy chọn riêng của môn cũ.
 * - Giữ nguyên sức học của lớp.
 */
export function applySubjectChange<T extends PackChoiceState>(
  state: T,
  nextPackId: string,
  packs: readonly SubjectPackInfo[]
): T {
  if (nextPackId === state.subjectPack) return state;
  const nextPack = findPack(packs, nextPackId);
  const defaultType = packLessonTypes(nextPack)[0]?.id ?? "";
  return {
    ...state,
    subjectPack: nextPackId,
    lessonTypeId: defaultType,
    activityMinutes: {},
    packOptions: {},
  };
}

/**
 * Dọn lựa chọn khi đổi loại tiết:
 * - Xóa số phút đã chỉnh tay (để chia lại theo tỷ lệ mặc định của loại tiết mới).
 * - Chỉ giữ lại các tùy chọn riêng vẫn áp dụng cho loại tiết mới và khác mặc định.
 */
export function applyLessonTypeChange<T extends PackChoiceState>(
  state: T,
  nextLessonTypeId: string,
  pack: SubjectPackInfo | null
): T {
  if (nextLessonTypeId === state.lessonTypeId) return state;
  return {
    ...state,
    lessonTypeId: nextLessonTypeId,
    activityMinutes: {},
    packOptions: filterPackOptions(pack, nextLessonTypeId, state.packOptions),
  };
}

/**
 * Cập nhật thời lượng tiết: nếu giáo viên đã tự chỉnh số phút thì chia lại theo tỷ lệ cũ;
 * nếu chưa tự chỉnh thì vẫn giữ rỗng để không gửi thừa lên máy chủ.
 */
export function applyDurationChange<T extends PackChoiceState>(
  state: T,
  nextDuration: number
): T {
  const hasCustomMinutes = Object.keys(state.activityMinutes).length > 0;
  const validDuration = Number.isInteger(nextDuration) && nextDuration >= 5 && nextDuration <= 240;
  return {
    ...state,
    durationMinutes: nextDuration,
    activityMinutes:
      hasCustomMinutes && validDuration
        ? rescaleActivityMinutes(state.activityMinutes, nextDuration)
        : state.activityMinutes,
  };
}

/**
 * Cập nhật một tùy chọn riêng của gói:
 * - Nếu chọn về đúng giá trị mặc định (hoặc xóa số về rỗng) thì bỏ khỏi packOptions để không gửi thừa.
 * - Nếu loại tiết chưa được ghi nhận mà gói có loại tiết thì chốt luôn loại tiết đang hiển thị.
 */
export function applyPackOptionChange<T extends PackChoiceState>(
  state: T,
  option: PackOption,
  nextValue: PackOptionValue | null,
  pack: SubjectPackInfo | null
): T {
  const nextOptions: Record<string, PackOptionValue> = { ...state.packOptions };
  if (nextValue === null || nextValue === option.default) {
    delete nextOptions[option.id];
  } else if (optionAccepts(option, nextValue)) {
    nextOptions[option.id] = nextValue;
  } else {
    return state;
  }
  const activeTypeId = selectedLessonType(pack, state.lessonTypeId)?.id ?? state.lessonTypeId;
  return {
    ...state,
    lessonTypeId: state.lessonTypeId || activeTypeId,
    packOptions: nextOptions,
  };
}

/**
 * Cập nhật số phút hoạt động khi giáo viên bấm + / -.
 * Tự chốt loại tiết đang hiển thị nếu lessonTypeId đang rỗng (máy chủ đòi có loại tiết khi gửi số phút).
 */
export function applyActivityMinuteStep<T extends PackChoiceState>(
  state: T,
  activityId: string,
  delta: number,
  pack: SubjectPackInfo | null
): T {
  const lessonType = selectedLessonType(pack, state.lessonTypeId);
  if (!lessonType) return state;
  const nextMinutes = adjustActivityMinutes(
    lessonType,
    state.activityMinutes,
    activityId,
    delta,
    state.durationMinutes
  );
  if (!nextMinutes) return state;
  return {
    ...state,
    lessonTypeId: state.lessonTypeId || lessonType.id,
    activityMinutes: nextMinutes,
  };
}

export interface PackChoicePayload {
  lesson_type_id?: string;
  activity_minutes?: Record<string, number>;
  ability_level: AbilityLevel;
  pack_options?: Record<string, PackOptionValue>;
}

/**
 * Chuẩn bị 4 trường lựa chọn để gửi lên máy chủ:
 * - Gói chưa tải xong hoặc đã bị rút: không xóa lựa chọn đang lưu; nếu có lựa chọn cũ thì bỏ qua
 *   không gửi đè để máy chủ giữ nguyên dữ liệu cũ khi sửa các ô khác.
 * - Gói hợp lệ: chỉ gửi số phút khi giáo viên đã tự chỉnh, chỉ gửi tùy chọn khác mặc định.
 */
export function choicesToPayload(
  state: PackChoiceState,
  packs?: readonly SubjectPackInfo[]
): PackChoicePayload {
  if (!packs) {
    return {
      lesson_type_id: state.lessonTypeId,
      activity_minutes: { ...state.activityMinutes },
      ability_level: state.abilityLevel,
      pack_options: { ...state.packOptions },
    };
  }

  const pack = findPack(packs, state.subjectPack);
  if (!pack) {
    // Danh sách môn chưa tải hoặc gói đã bị rút: không ghi đè lựa chọn đang lưu trên máy chủ.
    return {
      ability_level: state.abilityLevel,
    };
  }

  const types = packLessonTypes(pack);
  if (types.length === 0) {
    return {
      lesson_type_id: "",
      activity_minutes: {},
      ability_level: state.abilityLevel,
      pack_options: filterPackOptions(pack, "", state.packOptions),
    };
  }

  const matchedType = findLessonType(pack, state.lessonTypeId);
  const lessonTypeId = matchedType ? matchedType.id : "";
  // Loại tiết đang lưu đã bị rút khỏi gói: máy chủ không nhận tùy chọn khi thiếu loại tiết.
  const cleanedOptions = lessonTypeId
    ? filterPackOptions(pack, lessonTypeId, state.packOptions)
    : {};

  const hasCustomMinutes =
    lessonTypeId !== "" && Object.keys(state.activityMinutes).length > 0;
  const cleanedMinutes =
    hasCustomMinutes && matchedType
      ? displayedActivityMinutes(matchedType, state.activityMinutes, state.durationMinutes)
      : {};

  return {
    lesson_type_id: lessonTypeId,
    activity_minutes: cleanedMinutes,
    ability_level: state.abilityLevel,
    pack_options: cleanedOptions,
  };
}

export interface LessonPayloadInput extends PackChoiceState {
  title: string;
  gradeLevel: string;
  objectives: string;
  teachingGoals: string;
  includeImages: boolean;
  language: string;
  renderOptions: RenderOptions;
  curriculumItemId: string | null;
}

/** Chuyển giá trị form tiết dạy sang payload gửi lên máy chủ. */
export function buildLessonPayload(
  values: LessonPayloadInput,
  packs?: readonly SubjectPackInfo[]
): Omit<CreateLecturePayload, "material_id"> {
  return {
    title: values.title.trim() || undefined,
    grade_level: values.gradeLevel.trim(),
    duration_minutes: values.durationMinutes,
    objectives: values.objectives
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean),
    teaching_goals: values.teachingGoals.trim(),
    subject_pack: values.subjectPack,
    ...choicesToPayload(values, packs),
    include_images: values.includeImages,
    language: values.language,
    render_options: values.renderOptions,
    curriculum_item_id: values.curriculumItemId,
  };
}
