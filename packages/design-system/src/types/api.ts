/** Tài khoản, credit, học liệu và chương trình dạy (spec/06 mục 1.1 đến 1.5). */

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: "user" | "admin";
  is_active: boolean;
  credit_balance: number;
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

/** GET /credits (CreditBalanceResponse ở Python). */
export interface CreditOverview {
  credit_balance: number;
  transactions: CreditTransactionItem[];
}

/** Một khoảng trang (với PPTX là khoảng slide), tính cả hai đầu. */
/** Ảnh thu nhỏ của một trang tài liệu; null khi trang không vẽ được. */
export interface PageThumbnail {
  page: number;
  image: string | null;
}

export interface PageRange {
  page_start: number;
  page_end: number;
}

/** POST /materials/{id}/pages */
export type ReadPagesPayload = PageRange;

/** processing: máy chủ đang đọc ở nền, bài giảng chưa dùng được tài liệu. */
export type IndexingStatus = "ready" | "processing" | "failed";

/** Khoảng trang của lần đọc nền đang chạy hoặc vừa lỗi, và số trang đã OCR trong đó. */
export interface IndexingProgress extends PageRange {
  ocr_done: number;
  ocr_total: number;
}

export interface Material {
  id: string;
  filename: string;
  content_type: string;
  file_size: number;
  char_count: number;
  page_count: number;
  pages_read: PageRange[];
  ocr_used: boolean;
  indexing_status: IndexingStatus;
  indexing_error: string | null;
  /** Chỉ có khi indexing_status khác "ready". */
  indexing_progress: IndexingProgress | null;
  section_count: number;
  created_at: string;
}

/** Một hình lấy từ tài liệu. */
export interface MaterialImage {
  id: string;
  material_id: string;
  section_code: string;
  page_label: string;
  image_url: string;
  width: number;
  height: number;
}

export type ElementKind = "sticker" | "character" | "scene" | "motif";

export type ElementStatus = "auto" | "verified" | "hidden";

/** Một hình trong kho tái sử dụng (ElementResponse ở Python). */
export interface LibraryElement {
  id: string;
  title: string;
  kind: ElementKind;
  subject_pack: string;
  tags: string[];
  status: ElementStatus;
  has_alpha: boolean;
  width: number;
  height: number;
  usage_count: number;
  image_url: string;
}

/** GET /elements: một trang kết quả tìm kiếm kho hình. */
export interface ElementPage {
  items: LibraryElement[];
  total: number;
}

export type CurriculumStatus = "extracting" | "draft" | "ready" | "failed";

/** Một hoạt động trong tiết dạy. time_share là phần thời gian của tiết, từ 0 đến 1. */
export interface LessonActivity {
  activity: "opening" | "knowledge" | "practice" | "application";
  /** Tên hiển thị tiếng Việt, có thể để trống. */
  label: string;
  time_share: number;
}

export interface Curriculum {
  id: string;
  user_id: string;
  name: string;
  subject_name: string;
  grade_level: string;
  status: CurriculumStatus;
  lesson_structure: LessonActivity[] | null;
  error_message: string | null;
  is_public: boolean;
  created_at: string;
  updated_at: string;
}

/** Một bài trong chương trình dạy, lúc gửi lên. Ô AI không tìm thấy thì để trống. */
export interface CurriculumItemInput {
  /** Gửi id của bài đang có để sửa tại chỗ; không gửi thì tạo bài mới. */
  id?: string | null;
  item_index: number;
  topic: string;
  lesson_title: string;
  periods: number | null;
  objectives: string[];
  page_label: string | null;
}

export interface CurriculumItem extends CurriculumItemInput {
  id: string;
  curriculum_id: string;
  /** Tính từ số tiết. */
  duration_minutes: number | null;
  /** Đọc từ page_label, chưa so với số trang của tài liệu. */
  suggested_page_start: number | null;
  suggested_page_end: number | null;
}

export interface CurriculumDetail extends Curriculum {
  items: CurriculumItem[];
}

/** POST /curricula (multipart/form-data). Không gửi file hay chữ thì tạo bảng rỗng. */
export interface CreateCurriculumPayload {
  name: string;
  subject_name?: string;
  grade_level?: string;
  file?: File;
  page_start?: number;
  page_end?: number;
  pasted_text?: string;
  /** Số credit giáo viên vừa đồng ý; phí thật khác đi thì 409 cost_changed. */
  expected_cost?: number;
}

/** GET /curricula/quota: lượt AI tách bảng hôm nay. */
export interface ExtractionQuota {
  free_left: number;
  cost: number;
}

/** PUT /curricula/{id}. Đặt status = "ready" khi giáo viên duyệt. */
export interface UpdateCurriculumPayload {
  name: string;
  subject_name: string;
  grade_level: string;
  lesson_structure: LessonActivity[] | null;
  items: CurriculumItemInput[];
  status: "draft" | "ready";
  /** Chỉ Admin được đổi. */
  is_public: boolean;
}

/** Một mục trong danh sách cách đọc riêng của giáo viên. */
export interface Pronunciation {
  id: string;
  term: string;
  reading: string | null;
  created_at: string;
  updated_at: string;
}

/** POST /pronunciations */
export interface CreatePronunciationPayload {
  term: string;
  reading?: string | null;
}

/** PATCH /pronunciations/{id} */
export interface UpdatePronunciationPayload {
  term?: string;
  reading?: string | null;
}
