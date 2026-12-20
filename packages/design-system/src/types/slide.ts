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
}

export interface SlideSpec {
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
  image_url?: string | null;
  audio_url?: string | null;
  speaker_notes: string;
  narration_script: string;
  source_section_ids: string[];
  source_citations: string[];
  estimated_duration_sec: number;
}

export interface SlideDeckSpec {
  deck_title: string;
  subject_pack: string;
  pedagogical_framework: string;
  target_audience: string;
  learning_objectives: string[];
  theme: ThemeTokens;
  slides: SlideSpec[];
}

export type DetailLevel = "concise" | "balanced" | "detailed";
export type VideoResolution = "720p" | "1080p";
export type AnimationStyle = "smooth" | "minimal" | "none";
export type LectureOutputMode = "slides" | "video";

export interface SlideCustomization {
  theme_name: SlideThemeName | null;
  target_slide_count: number;
  detail_level: DetailLevel;
  show_citations: boolean;
}

export interface VideoCustomization {
  speech_rate: number;
  resolution: VideoResolution;
  animation_style: AnimationStyle;
  include_subtitles: boolean;
}

export interface RenderOptions {
  slide: SlideCustomization;
  video: VideoCustomization;
}

export interface SubjectPackDraft {
  name: string;
  description: string;
  pedagogical_framework: string;
  competency_standards: string[];
  slide_blueprint_rules: string;
  teacher_style_guidelines: string;
  preferred_layouts: SlideLayout[];
  critic_rubric: string[];
  default_theme_name: SlideThemeName;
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

export interface SubjectPackInfo {
  id: string;
  name: string;
  description: string;
  pedagogical_framework: string;
  competency_standards: string[];
  slide_blueprint_rules?: string;
  teacher_style_guidelines?: string;
  preferred_layouts: SlideLayout[];
  critic_rubric?: string[];
  default_theme_name?: SlideThemeName;
  source?: "builtin" | "custom";
  is_public?: boolean;
  is_owned?: boolean;
}

export const DEFAULT_RENDER_OPTIONS: RenderOptions = {
  slide: {
    theme_name: null,
    target_slide_count: 6,
    detail_level: "balanced",
    show_citations: true,
  },
  video: {
    speech_rate: 1.0,
    resolution: "1080p",
    animation_style: "smooth",
    include_subtitles: true,
  },
};
