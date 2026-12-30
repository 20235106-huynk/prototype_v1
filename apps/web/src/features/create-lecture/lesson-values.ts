/** Những gì giáo viên điền ở bước Chuẩn bị, và cách đổi sang dữ liệu gửi lên máy chủ. */
import {
  DEFAULT_RENDER_OPTIONS,
  type AbilityLevel,
  type CreateLecturePayload,
  type Lecture,
  type PackOptionValue,
  type RenderOptions,
  type SubjectPackInfo,
} from "@lecture/design-system";
import { buildLessonPayload, DEFAULT_ABILITY_LEVEL } from "./pack-choices";

export interface LessonValues {
  title: string;
  gradeLevel: string;
  durationMinutes: number;
  /** Giáo viên đã tự gõ số phút, nên 45 không còn là số mặc định. Không lưu lên máy chủ. */
  minutesTyped: boolean;
  /** Yêu cầu cần đạt, mỗi dòng một ý. */
  objectives: string;
  /** Ghi chú thêm của giáo viên cho AI. */
  teachingGoals: string;
  subjectPack: string;
  lessonTypeId: string;
  /** Chỉ có khóa khi giáo viên đã tự chỉnh số phút hoạt động. */
  activityMinutes: Record<string, number>;
  abilityLevel: AbilityLevel;
  /** Chỉ giữ các tùy chọn khác mặc định của gói môn. */
  packOptions: Record<string, PackOptionValue>;
  includeImages: boolean;
  language: string;
  renderOptions: RenderOptions;
  /** Bài trong chương trình dạy đang gắn với bài giảng. */
  curriculumItemId: string | null;
  /** Chương trình chứa bài đó, để mở lại đúng chương trình. Máy chủ tự suy ra nên không gửi. */
  curriculumId: string | null;
}

export const EMPTY_LESSON: LessonValues = {
  title: "",
  gradeLevel: "",
  durationMinutes: 45,
  minutesTyped: false,
  objectives: "",
  teachingGoals: "",
  subjectPack: "general",
  lessonTypeId: "",
  activityMinutes: {},
  abilityLevel: DEFAULT_ABILITY_LEVEL,
  packOptions: {},
  includeImages: true,
  language: "vi",
  renderOptions: DEFAULT_RENDER_OPTIONS,
  curriculumItemId: null,
  curriculumId: null,
};

export function lessonFromLecture(lecture: Lecture): LessonValues {
  return {
    title: lecture.title,
    gradeLevel: lecture.grade_level,
    durationMinutes: lecture.duration_minutes,
    minutesTyped: false,
    objectives: lecture.objectives.join("\n"),
    teachingGoals: lecture.teaching_goals ?? "",
    subjectPack: lecture.subject_pack,
    lessonTypeId: lecture.lesson_type_id ?? "",
    activityMinutes: lecture.activity_minutes ? { ...lecture.activity_minutes } : {},
    abilityLevel: lecture.ability_level ?? DEFAULT_ABILITY_LEVEL,
    packOptions: lecture.pack_options ? { ...lecture.pack_options } : {},
    includeImages: lecture.include_images,
    language: lecture.language,
    renderOptions: lecture.render_options ?? DEFAULT_RENDER_OPTIONS,
    curriculumItemId: lecture.curriculum_item_id,
    curriculumId: lecture.curriculum_id,
  };
}

export function lessonToPayload(
  values: LessonValues,
  packs?: readonly SubjectPackInfo[]
): Omit<CreateLecturePayload, "material_id"> {
  return buildLessonPayload(values, packs);
}
