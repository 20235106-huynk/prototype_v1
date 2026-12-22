/**
 * Kiểu dữ liệu cho luồng làm bài theo từng bước (spec/11, spec/02, spec/06).
 * Máy chủ chưa trả các kiểu này; hiện chỉ các component khung trong apps/web dùng tới.
 */
import type { LectureJobStatus } from "./api";

export type LectureStatus = "draft" | "outline_ready" | "slides_ready";

export type RunKind =
  | "outline"
  | "slides"
  | "slide_rewrite"
  | "image"
  | "narration"
  | "video";

/** Một lần AI chạy cho một bài giảng (bảng lecture_jobs). */
export interface LectureRun {
  id: string;
  kind: RunKind;
  status: LectureJobStatus | "cancelled";
  progress: number;
  error_message: string | null;
}

/** Một dòng trong danh sách bài giảng. */
export interface LectureSummary {
  id: string;
  title: string;
  subject_pack: string;
  status: LectureStatus;
  /** Lần chạy đang hoạt động hoặc lần lỗi gần nhất. */
  job: LectureRun | null;
}

export interface OutlineSection {
  title: string;
  activity: string;
  learning_goal: string;
  /** Yêu cầu cần đạt mà phần này phụ trách. */
  objectives: string[];
  minutes: number;
  slide_count: number;
  source_section_ids: string[];
}

export type GroundingStatus = "grounded" | "needs_review";

/** Thông tin độ tin cậy của một slide. */
export interface SlideTrustInfo {
  grounding_status: GroundingStatus;
  grounding_issues: string[];
  teacher_edited: boolean;
  teacher_reviewed: boolean;
}

/** Phần của một slide mà bước duyệt lời đọc cần tới. */
export interface NarrationSlide {
  slide_id: string;
  title: string;
  narration_script: string;
}

export type CurriculumStatus = "extracting" | "draft" | "ready" | "failed";

export interface Curriculum {
  id: string;
  name: string;
  subject_name: string;
  grade_level: string;
  status: CurriculumStatus;
  error_message: string | null;
}

/** Một bài trong chương trình dạy. Ô AI không tìm thấy thì để trống. */
export interface CurriculumItem {
  id: string;
  item_index: number;
  topic: string;
  lesson_title: string;
  periods: number | null;
  objectives: string[];
  page_label: string | null;
}

export type CreditTransactionType =
  | "admin_grant"
  | "admin_deduct"
  | "job_charge"
  | "job_refund";

export interface CreditTransactionItem {
  id: string;
  lecture_job_id: string | null;
  amount: number;
  balance_after: number;
  tx_type: CreditTransactionType;
  description: string;
  created_at: string;
}
