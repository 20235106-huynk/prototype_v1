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

export interface PlanChunkEvent {
  job_id: string;
  delta: string;
}

export interface AgentStreamEvent extends AgentTraceEntry {
  job_id: string;
}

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
