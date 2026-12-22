import type {
  LectureOutputMode,
  RenderOptions,
  SlideDeckSpec,
} from "./slide";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: "user" | "admin";
  is_active: boolean;
  credit_balance: number;
}

// TODO(PR-PIPE-02): Thêm indexing_status ("ready" | "processing" | "failed") và indexing_error.
// TODO(PR-FE-10): Thêm kiểu cho khoảng trang đã đọc (pages_read).
export interface Material {
  id: string;
  filename: string;
  content_type: string;
  file_size: number;
  char_count: number;
  page_count: number;
  ocr_used: boolean;
  section_count: number;
  created_at: string;
}

// TODO(PR-FLOW-01): Thêm "cancelled"; LectureStatus và RunKind đã có ở lecture-flow.ts.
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
  | "failed";

export interface AgentTraceEntry {
  agent: "CurriculumArchitect" | "SubjectTeacher" | "PedagogicalCritic" | string;
  action: string;
  detail: string;
  score?: number;
  issues?: string[];
}

// TODO(PR-FLOW-01): Tách thành Lecture (nội dung) và LectureRun (lần chạy) theo spec/02.
export interface LectureJob {
  id: string;
  material_id: string;
  title: string;
  subject_pack: string;
  output_mode: LectureOutputMode;
  include_images: boolean;
  language: string;
  voice: string;
  status: LectureJobStatus;
  progress: number;
  credit_cost: number;
  lesson_plan_md: string | null;
  deck_json: SlideDeckSpec | null;
  render_options: RenderOptions | null;
  agent_trace: AgentTraceEntry[] | null;
  slide_html_url: string | null;
  slide_image_urls: string[];
  video_url: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

// TODO(PR-FLOW-04): Thêm kiểu cho lệnh soạn slide và Tạo nhanh; lần chạy slides không nhận voice.
// TODO(PR-FE-10): Thêm grade_level, duration_minutes, teaching_goals, source_page_start/end,
//   curriculum_item_id; bỏ output_mode và voice.
export interface CreateLecturePayload {
  material_id: string;
  title?: string;
  subject_pack?: string;
  output_mode: LectureOutputMode;
  include_images: boolean;
  language?: string;
  voice?: string;
  render_options?: RenderOptions;
}

export interface UpdateDeckPayload {
  deck: SlideDeckSpec;
  output_mode?: LectureOutputMode;
  voice?: string;
  render_options?: RenderOptions;
}

// TODO(PR-FE-08): Thêm CreditOverview cho GET /credits (CreditTransactionItem ở lecture-flow.ts).
export interface PlanChunkEvent {
  job_id: string;
  delta: string;
}

export interface AgentStreamEvent extends AgentTraceEntry {
  job_id: string;
}

// TODO(PR-FLOW-01): Sự kiện tiến độ có thêm kind; thêm sự kiện snapshot và cancelled.
export interface ProgressStreamEvent {
  job_id: string;
  status: LectureJobStatus;
  progress: number;
  message?: string;
}

export interface CompletedStreamEvent {
  job_id: string;
  status: "completed";
  progress: 100;
  slide_html_url: string | null;
  slide_image_urls: string[];
  video_url: string | null;
}

export interface FailedStreamEvent {
  job_id: string;
  status: "failed";
  error: string;
}
