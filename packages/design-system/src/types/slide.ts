import type { LessonActivity } from "./api";
import type { BackgroundMotif, SlideElement } from "./elements";
import type { Figure } from "./figure";

export type SlideThemeName =
  | "academic_dark"
  | "modern_light"
  | "minimal_slate"
  | "stem_blueprint";

export type SlideLayout =
  | "title"
  | "bullets"
  | "two_column"
  | "image_split"
  | "visual_focus"
  | "formula_walkthrough"
  | "code_walkthrough"
  | "summary";

export type BloomLevel =
  | "remember"
  | "understand"
  | "apply"
  | "analyze"
  | "evaluate"
  | "create";

export interface ThemeTokens {
  name: SlideThemeName;
  background_color: string;
  surface_color: string;
  primary_color: string;
  accent_color: string;
  text_color: string;
  muted_text_color: string;
  border_color?: string;
  code_background?: string;
  font_family: string;
  mono_font_family?: string;
}

export interface SlideThemePreset extends ThemeTokens {
  label: string;
  description: string;
  is_dark: boolean;
  warning_color: string;
  danger_color: string;
}

/** Nguồn của hình: lấy từ tài liệu, AI tạo, giáo viên tự thêm, hoặc vẽ từ thông số. */
export type ImageSource = "material" | "ai" | "teacher" | "drawn";

/** Kết quả đối chiếu với tài liệu. needs_review gồm cả trường hợp bước kiểm tra bị lỗi.
 * manual dùng cho slide do giáo viên tự thêm, không hiện cảnh báo AI chưa đối chiếu. */
export type GroundingStatus = "grounded" | "needs_review" | "manual";

/** Ba thông tin độ tin cậy của một slide, tách nhau để cái này không che cái kia. */
export interface SlideTrustInfo {
  grounding_status: GroundingStatus;
  grounding_issues: string[];
  teacher_edited: boolean;
  /** Chỉ nút "Tôi đã kiểm tra" đặt được. */
  teacher_reviewed: boolean;
}

export interface SlideCaption {
  text: string;
  start: number;
  end: number;
}

export interface SlideSpec extends SlideTrustInfo {
  /** Mã cố định, sắp xếp lại không đổi. */
  slide_id: string;
  slide_number: number;
  layout: SlideLayout;
  title: string;
  subtitle?: string | null;
  bloom_level?: BloomLevel;
  bullets: string[];
  left_column: string[];
  right_column: string[];
  formula_latex?: string | null;
  code_block?: string | null;
  code_language?: string | null;
  callout?: string | null;
  image_prompt?: string | null;
  /** Gợi ý hiện ở khung chờ hình, viết bằng ngôn ngữ của bài. */
  image_hint?: string | null;
  /** Các khối thành phần sư phạm chuyên môn (tùy chọn để tương thích ngược bài cũ). */
  elements?: SlideElement[];
  /** Mã phần tử trong kho Visual Element tái sử dụng nếu hình lấy từ kho. */
  visual_element_id?: string | null;
  image_key?: string | null;
  image_source?: ImageSource | null;
  /** Thông số của hình khoa học, có khi image_source là "drawn". */
  figure?: Figure | null;
  /** Máy chủ điền khi trả về. */
  image_url?: string | null;
  audio_key?: string | null;
  audio_hash?: string | null;
  /** Số lần cho đọc lại từng câu. Máy chủ giữ, web không gửi lên. */
  voice_takes?: Record<string, number>;
  captions?: SlideCaption[] | null;
  audio_url?: string | null;
  speaker_notes: string;
  /** Lời đọc cho video. Rỗng cho tới lần chạy "narration". */
  narration_script: string;
  narration_source_hash?: string | null;
  /** Giáo viên đã sửa tay, AI không được tự ghi đè. */
  narration_edited: boolean;
  source_section_ids: string[];
  source_citations: string[];
  /** Bản lưu trước của riêng slide này (cho slide_rewrite), không ghi đè cả bộ. */
  previous_slide?: Record<string, unknown> | null;
  /** Khoảng nghỉ riêng sau lời đọc (giây, 0..5); null dùng mặc định 0.6s. */
  pause_after_sec?: number | null;
  /** Ẩn slide khỏi video (vẫn giữ khi trình chiếu và xuất PowerPoint). */
  hidden_from_video?: boolean;
  estimated_duration_sec: number;
}

export interface SlideDeckSpec {
  deck_title: string;
  subject_pack: string;
  pedagogical_framework: string;
  target_audience: string;
  learning_objectives: string[];
  /** Họa tiết nền mờ theo môn học (trình duyệt và Remotion đọc trực tiếp từ JSON bài giảng). */
  background_motif?: BackgroundMotif;
  theme: ThemeTokens;
  slides: SlideSpec[];
  /** Hash dàn ý đã dùng để soạn. */
  outline_hash?: string | null;
}

export type DetailLevel = "concise" | "balanced" | "detailed";
export type VideoResolution = "720p" | "1080p";
export type AnimationStyle = "smooth" | "minimal" | "none";

export interface SlideCustomization {
  theme_name: SlideThemeName | null;
  /** null: số slide tùy nội dung bài. Có số: giáo viên muốn đúng chừng đó slide. */
  target_slide_count: number | null;
  detail_level: DetailLevel;
  show_citations: boolean;
}

export interface VideoCustomization {
  voice: string;
  speech_rate: number;
  resolution: VideoResolution;
  animation_style: AnimationStyle;
  include_subtitles: boolean;
}

export interface RenderOptions {
  slide: SlideCustomization;
  video: VideoCustomization;
}

/** Một mục cần có: thấy một từ khóa bất kỳ hoặc đúng dấu hiệu signal thì coi là có. */
export interface Requirement {
  label: string;
  keywords: string[];
  signal: "formula" | "code" | "question" | "image" | null;
}

export interface SubjectStandards {
  lesson_structure: LessonActivity[];
  required_inputs: Requirement[];
  required_outputs: Requirement[];
  figure_kinds: Figure["kind"][];
}

export interface SubjectPackDraft {
  name: string;
  description: string;
  pedagogical_framework: string;
  competency_standards: string[];
  slide_blueprint_rules: string;
  teacher_style_guidelines: string;
  preferred_layouts: SlideLayout[];
  preferred_elements?: string[];
  visual_style_prompt?: string;
  background_motif?: BackgroundMotif;
  critic_rubric: string[];
  default_theme_name: SlideThemeName;
  /** Không gửi khi sửa gói thì máy chủ giữ tiêu chuẩn đang có. */
  standards?: SubjectStandards | null;
}

export interface GeneratePackDraftPayload {
  subject_name: string;
  target_audience: string;
  teaching_notes: string;
  language?: string;
}

export interface SaveCustomPackPayload extends SubjectPackDraft {
  is_public?: boolean;
}

export interface PackActivity {
  id: string;
  label: string;
  role: LessonActivity["activity"];
  time_share: number;
}

export interface PackLessonType {
  id: string;
  label: string;
  activities: PackActivity[];
}

export interface PackOptionChoice {
  value: string;
  label: string;
}

export interface PackOption {
  id: string;
  label: string;
  kind: "single" | "toggle" | "number";
  choices: PackOptionChoice[];
  default: string | number | boolean | null;
  minimum: number | null;
  maximum: number | null;
  lesson_types: string[];
}

export interface SubjectPackInfo {
  id: string;
  name: string;
  description: string;
  pedagogical_framework: string;
  competency_standards: string[];
  slide_blueprint_rules?: string;
  teacher_style_guidelines?: string;
  preferred_layouts: SlideLayout[];
  preferred_elements?: string[];
  visual_style_prompt?: string;
  background_motif?: BackgroundMotif;
  critic_rubric?: string[];
  default_theme_name?: SlideThemeName;
  standards?: SubjectStandards;
  lesson_types?: PackLessonType[];
  options?: PackOption[];
  source?: "builtin" | "custom";
  is_public?: boolean;
  is_owned?: boolean;
}

export const DEFAULT_RENDER_OPTIONS: RenderOptions = {
  slide: {
    theme_name: null,
    target_slide_count: null,
    detail_level: "balanced",
    show_citations: true,
  },
  video: {
    voice: "vi-female-1",
    speech_rate: 1.0,
    resolution: "1080p",
    animation_style: "smooth",
    include_subtitles: true,
  },
};
