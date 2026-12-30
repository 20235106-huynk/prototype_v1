/**
 * Bài giảng theo từng bước và sự kiện SSE (spec/11, spec/06 mục 1.6 và 3).
 * Bản Python tương ứng: apps/api/app/domains/lectures/schemas.py.
 */
import type { Figure } from "./figure";
import type {
  RenderOptions,
  SlideCaption,
  SlideDeckSpec,
  SlideSpec,
  SlideThemeName,
  VideoCustomization,
} from "./slide";

export type LectureStatus = "draft" | "outline_ready" | "slides_ready";

export type AbilityLevel = "support" | "standard" | "advanced";

export type PackOptionValue = string | number | boolean;

export type RunKind =
  | "outline"
  | "slides"
  | "slide_rewrite"
  | "image"
  | "narration"
  | "video";

export type LectureJobStatus =
  | "queued"
  | "analyzing"
  | "planning"
  | "generating_deck"
  | "generating_images"
  | "rendering_slides"
  | "synthesizing_audio"
  | "assembling_video"
  | "completed"
  | "failed"
  | "cancelled";

export interface AgentTraceEntry {
  agent: "CurriculumArchitect" | "SubjectTeacher" | "PedagogicalCritic" | string;
  action: string;
  detail: string;
  score?: number;
  issues?: string[];
}

/** Một lần AI chạy cho một bài giảng. */
export interface LectureRun {
  id: string;
  lecture_id: string;
  kind: RunKind;
  status: LectureJobStatus;
  progress: number;
  credit_cost: number;
  target_slide_ids: string[] | null;
  agent_trace: AgentTraceEntry[] | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

/** Kết quả của nút Dừng. */
export interface CancelledRun extends LectureRun {
  /** Tổng số credit đã hoàn cho lần chạy này. */
  refunded_credits: number;
}

/** Một mục tài liệu của bài. */
export interface SourceSection {
  section_code: string;
  heading: string;
  /** null: tài liệu không chia trang. */
  page_start: number | null;
  page_end: number | null;
}

/** Một mục tài liệu mà slide tham chiếu, kèm nội dung gốc. */
export interface SlideSource extends SourceSection {
  content: string;
}

/** Câu trả lời của mọi lệnh chạy AI (202). */
export interface RunAccepted {
  job: LectureRun;
}

/** Nội dung "detail" của lỗi 409. */
export interface ConflictDetail {
  code:
    | "run_active"
    | "content_locked"
    | "version_conflict"
    | "not_ready"
    | "narration_not_ready"
    | "cost_changed"
    | "material_in_use"
    | "curriculum_unavailable"
    | "term_not_found"
    | "sentence_not_found";
  message: string;
  slide_ids?: string[] | null;
}

/** Một dòng trong danh sách bài giảng. */
export interface LectureSummary {
  id: string;
  material_id: string | null;
  title: string;
  grade_level: string;
  duration_minutes: number;
  subject_pack: string;
  language: string;
  status: LectureStatus;
  has_video: boolean;
  active_run: LectureRun | null;
  last_failed_run: LectureRun | null;
  created_at: string;
  updated_at: string;
}

export interface LectureVideo {
  job_id: string;
  video_url: string;
  created_at: string;
  /** Giây bắt đầu của từng slide trong video; video cũ có thể không có. */
  chapters: VideoChapter[];
}

export interface SlideUncheckedTerms {
  slide_id: string;
  terms: string[];
}

/** Toàn bộ một bài giảng (LectureDetail ở Python). */
export interface Lecture extends LectureSummary {
  include_images: boolean;
  teaching_goals: string;
  objectives: string[];
  lesson_type_id: string;
  activity_minutes: Record<string, number>;
  ability_level: AbilityLevel;
  pack_options: Record<string, PackOptionValue>;
  source_page_start: number | null;
  source_page_end: number | null;
  curriculum_item_id: string | null;
  /** Chương trình chứa bài trên. Có mã không có nghĩa là còn quyền xem chương trình đó. */
  curriculum_id: string | null;
  source_lecture_id: string | null;
  outline: OutlineSection[] | null;
  outline_outdated: boolean;
  source_sections: SourceSection[];
  /** Số giây lần đang chạy thường mất. null: không có lần chạy hoặc chưa đủ dữ liệu. */
  active_run_typical_seconds: number | null;
  deck: SlideDeckSpec | null;
  slides_outdated: boolean;
  has_previous_deck: boolean;
  content_version: number;
  render_options: RenderOptions | null;
  latest_video: LectureVideo | null;
  video_outdated: boolean;
  missing_narration_slide_ids: string[];
  stale_narration_slide_ids: string[];
  /** Lời đọc còn LaTeX, mũi tên hoặc Markdown nên máy đọc có thể sai. */
  symbol_narration_slide_ids: string[];
  unchecked_terms: SlideUncheckedTerms[];
  /** Số lượt nghe thử miễn phí còn lại hôm nay (UTC) của tài khoản. */
  narration_previews_left: number;
  share_token: string | null;
  missing_inputs: string[];
  missing_outputs: string[];
}

/** POST /lectures: tạo bài nháp. Cho phép chưa gắn học liệu. */
export interface CreateLecturePayload {
  material_id?: string | null;
  source_page_start?: number | null;
  source_page_end?: number | null;
  curriculum_item_id?: string | null;
  title?: string | null;
  grade_level?: string;
  duration_minutes?: number;
  teaching_goals?: string;
  objectives?: string[];
  subject_pack?: string;
  lesson_type_id?: string;
  activity_minutes?: Record<string, number>;
  ability_level?: AbilityLevel;
  pack_options?: Record<string, PackOptionValue>;
  language?: string;
  include_images?: boolean;
  render_options?: RenderOptions;
}

/** PATCH /lectures/{id}. Trường không gửi thì giữ nguyên. */
export interface UpdateLecturePayload extends Partial<CreateLecturePayload> {
  content_version: number;
}

export interface OutlineSection {
  title: string;
  activity: string;
  learning_goal: string;
  /** Yêu cầu cần đạt mà phần này phụ trách. */
  objectives: string[];
  minutes: number;
  /** null: AI soạn dần tới khi đủ nội dung. Có số: giáo viên đã đặt trước. */
  slide_count: number | null;
  source_section_ids: string[];
}

/** PUT /lectures/{id}/outline */
export interface SaveOutlinePayload {
  content_version: number;
  sections: OutlineSection[];
}

/** Một slide lúc lưu: chỉ có nội dung, không có URL, key hay kết quả đối chiếu. */
export interface SlideInput
  extends Pick<
    SlideSpec,
    | "layout"
    | "title"
    | "subtitle"
    | "bloom_level"
    | "bullets"
    | "left_column"
    | "right_column"
    | "formula_latex"
    | "code_block"
    | "code_language"
    | "callout"
    | "image_prompt"
    | "image_hint"
    | "elements"
    | "speaker_notes"
    | "narration_script"
    | "teacher_reviewed"
    | "pause_after_sec"
    | "hidden_from_video"
  > {
  /** Để trống là slide mới. */
  slide_id?: string | null;
  /** Nút xác nhận lời đọc cũ vẫn đúng. */
  narration_confirmed?: boolean;
}

/** PATCH /lectures/{id}/deck */
export interface SaveDeckPayload {
  content_version: number;
  deck_title: string;
  theme_name?: SlideThemeName | null;
  slides: SlideInput[];
}

/** POST /lectures/{id}/images */
export interface CreateImagesPayload {
  slides: {
    slide_id: string;
    image_prompt?: string | null;
    kind?: "scene" | "sticker";
  }[];
}

/** PUT /lectures/{id}/slides/{slide_id}/figure */
export interface UpdateFigurePayload {
  content_version: number;
  figure: Figure;
}

/** PUT /lectures/{id}/slides/{slide_id}/image (multipart/form-data). Gửi đúng một trường. */
export interface AttachImagePayload {
  file?: File;
  material_image_id?: string;
  element_id?: string;
}

/** Phần chung của các lệnh AI có phí thay đổi được: dàn ý, lời đọc, nghe thử, video. */
export interface RunPayload {
  /** Số credit giáo viên vừa đồng ý; phí thật khác đi thì 409 cost_changed, không trừ tiền. */
  expected_cost?: number;
}

/** POST /lectures/{id}/narration */
export interface NarrationPayload extends RunPayload {
  overwrite_slide_ids?: string[];
}

export interface NarrationPreviewTrial {
  term: string;
  reading: string;
}

export interface NarrationPreviewPayload extends RunPayload {
  slide_id: string;
  voice?: string;
  speech_rate?: number;
  trial?: NarrationPreviewTrial;
  /** Chỉ nghe câu này; để trống là cả cảnh. Không gửi cùng trial. */
  sentence?: string;
  /** Tạo giọng mới cho câu dù đã có. */
  reread?: boolean;
}

export interface NarrationPreview {
  slide_id: string;
  audio_url: string;
}

/** Một câu trong lời đọc; phát đoạn start–end của audio_url. Chưa có giọng thì cả ba là null. */
export interface SentenceAudio {
  text: string;
  audio_url: string | null;
  start: number | null;
  end: number | null;
}

/** Giọng đọc đã lưu của một slide, nếu khớp giọng, tốc độ và lời đọc hiện tại. */
export interface SceneAudio {
  slide_id: string;
  audio_url: string | null;
  duration_sec: number | null;
  captions: SlideCaption[] | null;
  sentences: SentenceAudio[];
}

/** GET /lectures/{id}/narration/audio */
export interface SceneAudioResponse {
  scenes: SceneAudio[];
}

/** Phần của một slide mà bước duyệt lời đọc cần tới. */
export type NarrationSlide = Pick<SlideSpec, "slide_id" | "title" | "narration_script">;

/** POST /lectures/{id}/videos */
export interface CreateVideoPayload extends VideoCustomization, RunPayload {}

export interface VideoUpdatePlan {
  rewrite_slide_ids: string[];
  revoice_slide_ids: string[];
  cost: number;
}

/** Số lượt miễn phí còn lại trong ngày UTC của tài khoản. */
export interface DailyFreeQuota {
  curriculum_extractions: number;
  outline_runs: number;
  narration_runs: number;
  narration_previews: number;
}

/** GET /lectures/{id}/estimate. Web chỉ hiển thị, không tự tính tiền. */
export interface LectureEstimate {
  outline_cost: number;
  slides_cost: number;
  slide_rewrite_cost: number;
  image_cost_per_slide: number;
  narration_cost: number;
  preview_cost: number;
  daily_free_remaining: DailyFreeQuota;
  missing_image_slide_ids: string[];
  video_cost: number;
  video_update: VideoUpdatePlan | null;
  max_deck_slides: number;
  image_generation_enabled: boolean;
}

export interface ShareLink {
  share_token: string;
  url: string;
}

/** Mốc thời gian một phần/slide trong video chia sẻ. */
export interface VideoChapter {
  title: string;
  start_sec: number;
}

/** GET /share/{token}: thứ duy nhất học sinh thấy. */
export interface SharedVideo {
  title: string;
  video_url: string;
  chapters: VideoChapter[];
}

// Sự kiện SSE. Sự kiện "snapshot" gửi nguyên đối tượng Lecture.

export interface PlanChunkEvent {
  job_id: string;
  delta: string;
}

export interface AgentStreamEvent extends AgentTraceEntry {
  job_id: string;
}

export interface ProgressStreamEvent {
  job_id: string;
  kind: RunKind;
  status: LectureJobStatus;
  progress: number;
  message?: string;
}

export interface CompletedStreamEvent {
  job_id: string;
  kind: RunKind;
  status: "completed";
  progress: 100;
}

export interface FailedStreamEvent {
  job_id: string;
  kind: RunKind;
  status: "failed";
  error: string;
}

export interface CancelledStreamEvent {
  job_id: string;
  kind: RunKind;
  status: "cancelled";
  refunded: number;
}
