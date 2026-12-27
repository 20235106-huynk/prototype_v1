/** Những gì giáo viên điền ở bước Chuẩn bị, và cách đổi sang dữ liệu gửi lên máy chủ. */
import {
  DEFAULT_RENDER_OPTIONS,
  type CreateLecturePayload,
  type Lecture,
  type RenderOptions,
} from "@lecture/design-system";

export interface LessonValues {
  title: string;
  gradeLevel: string;
  durationMinutes: number;
  /** Giáo viên đã tự gõ số phút, nên 45 không còn là số mặc định. Không lưu lên máy chủ. */
  minutesTyped: boolean;
  /** Yêu cầu cần đạt, mỗi dòng một ý. */
  objectives: string;
  subjectPack: string;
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
  subjectPack: "general",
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
    subjectPack: lecture.subject_pack,
    includeImages: lecture.include_images,
    language: lecture.language,
    renderOptions: lecture.render_options ?? DEFAULT_RENDER_OPTIONS,
    curriculumItemId: lecture.curriculum_item_id,
    curriculumId: lecture.curriculum_id,
  };
}

export function lessonToPayload(
  values: LessonValues
): Omit<CreateLecturePayload, "material_id"> {
  return {
    title: values.title.trim() || undefined,
    grade_level: values.gradeLevel.trim(),
    duration_minutes: values.durationMinutes,
    objectives: values.objectives
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean),
    subject_pack: values.subjectPack,
    include_images: values.includeImages,
    language: values.language,
    render_options: values.renderOptions,
    curriculum_item_id: values.curriculumItemId,
  };
}
