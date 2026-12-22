import type {
  CreateLecturePayload,
  GeneratePackDraftPayload,
  LectureJob,
  Material,
  SaveCustomPackPayload,
  SubjectPackDraft,
  SubjectPackInfo,
  UpdateDeckPayload,
  User,
} from "@lecture/design-system";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export type {
  CreateLecturePayload,
  GeneratePackDraftPayload,
  LectureJob,
  Material,
  SaveCustomPackPayload,
  SubjectPackDraft,
  SubjectPackInfo,
  UpdateDeckPayload,
  User,
};

// TODO(PR-FE-01): Gặp 401 (trừ /auth/login, /auth/refresh) thì gọi /auth/refresh rồi gửi lại. Dùng
//   chung một refreshPromise để nhiều request chỉ refresh một lần.
async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string
): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}/api/v1${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json();
}

// TODO(PR-FE-01): Lưu refresh_token trả về đây cùng access_token; thêm hàm gọi /auth/refresh.
export function login(email: string, password: string) {
  return apiFetch<{ access_token: string; refresh_token: string }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function getMe(token: string) {
  return apiFetch<User>("/auth/me", {}, token);
}

export function listSubjectPacks(token?: string) {
  return apiFetch<SubjectPackInfo[]>("/packs", {}, token);
}

export function generatePackDraft(token: string, payload: GeneratePackDraftPayload) {
  return apiFetch<SubjectPackDraft>(
    "/packs/generate-draft",
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

export function createCustomPack(token: string, payload: SaveCustomPackPayload) {
  return apiFetch<SubjectPackInfo>(
    "/packs",
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

export function updateCustomPack(
  token: string,
  slug: string,
  payload: SaveCustomPackPayload
) {
  return apiFetch<SubjectPackInfo>(
    `/packs/${encodeURIComponent(slug)}`,
    { method: "PUT", body: JSON.stringify(payload) },
    token
  );
}

export function deleteCustomPack(token: string, slug: string) {
  return apiFetch<void>(
    `/packs/${encodeURIComponent(slug)}`,
    { method: "DELETE" },
    token
  );
}

// TODO(PR-FE-10): Thêm hàm đọc thêm khoảng trang (/materials/{id}/pages) và lấy ảnh xem trước
//   trang.
// TODO(PR-PIPE-02): Thêm getMaterial(id) để hỏi indexing_status trong lúc tài liệu đang quét OCR.
export function uploadMaterial(token: string, file: File) {
  const form = new FormData();
  form.append("file", file);
  return apiFetch<Material>("/materials/upload", { method: "POST", body: form }, token);
}

// TODO(PR-FE-03): Dùng hàm này cho chế độ "Chọn tài liệu đã có" trong form tạo bài.
export function listMaterials(token: string) {
  return apiFetch<Material[]>("/materials", {}, token);
}

// TODO(PR-FE-10): POST /lectures đổi thành tạo bài nháp, chưa trừ credit; thêm /estimate,
//   /quick-create.
// TODO(PR-FE-16): Thêm các hàm gọi /curricula: danh sách, tạo, xem, lưu, xóa.
export function createLecture(token: string, payload: CreateLecturePayload) {
  return apiFetch<LectureJob>(
    "/lectures",
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

// TODO(PR-FE-09): Thêm deleteLecture(id) gọi DELETE /lectures/{id}.
export function listLectures(token: string) {
  return apiFetch<LectureJob[]>("/lectures", {}, token);
}

// TODO(PR-FE-11): Thêm hàm đề xuất, lưu, duyệt dàn ý và dừng lần chạy.
// TODO(PR-FE-15): Thêm hàm gọi /share/{token} không gửi Authorization.
// TODO(PR-FE-08): Thêm getCredits(token) gọi GET /credits.
export function getLecture(token: string, jobId: string) {
  return apiFetch<LectureJob>(`/lectures/${jobId}`, {}, token);
}

// TODO(PR-FE-12): Đổi thành chỉ lưu slide kèm content_version; thêm hàm soạn lại slide và khôi
//   phục.
// TODO(PR-FE-07): Thêm hàm tải export.pptx, tạo hình AI (/images) và tải hình của giáo viên.
// TODO(PR-FE-14): Thêm hàm viết lời đọc, nghe thử, dựng video và bật/tắt link chia sẻ.
// TODO(PR-LIB-06): Thêm hàm tìm hình trong kho (GET /elements).
export function updateDeckAndRerender(
  token: string,
  jobId: string,
  payload: UpdateDeckPayload
) {
  return apiFetch<LectureJob>(
    `/lectures/${jobId}/deck`,
    { method: "PATCH", body: JSON.stringify(payload) },
    token
  );
}
