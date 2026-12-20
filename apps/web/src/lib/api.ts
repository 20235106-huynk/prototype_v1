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

export function uploadMaterial(token: string, file: File) {
  const form = new FormData();
  form.append("file", file);
  return apiFetch<Material>("/materials/upload", { method: "POST", body: form }, token);
}

export function listMaterials(token: string) {
  return apiFetch<Material[]>("/materials", {}, token);
}

export function createLecture(token: string, payload: CreateLecturePayload) {
  return apiFetch<LectureJob>(
    "/lectures",
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

export function listLectures(token: string) {
  return apiFetch<LectureJob[]>("/lectures", {}, token);
}

export function getLecture(token: string, jobId: string) {
  return apiFetch<LectureJob>(`/lectures/${jobId}`, {}, token);
}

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
