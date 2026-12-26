import type { ConflictDetail } from "@lecture/design-system";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

/** Lỗi máy chủ trả về. conflict chỉ có khi mã 409 kèm ConflictDetail. */
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public conflict: ConflictDetail | null = null
  ) {
    super(message);
  }
}

/** Đổi nội dung "detail" của máy chủ thành lỗi có câu thông báo đọc được. */
function toApiError(status: number, detail: unknown): ApiError {
  const conflict =
    status === 409 && typeof detail === "object" && detail !== null && "code" in detail
      ? (detail as ConflictDetail)
      : null;
  if (conflict) return new ApiError(conflict.message, status, conflict);
  if (typeof detail === "string" && detail) return new ApiError(detail, status);
  if (status === 501) return new ApiError("Tính năng này đang được xây dựng.", status);
  if (status === 422) return new ApiError("Thông tin chưa hợp lệ, bạn kiểm tra lại.", status);
  return new ApiError(`Máy chủ đang gặp lỗi (mã ${status}). Bạn thử lại sau.`, status);
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Đã xảy ra lỗi.";
}

let refreshPromise: Promise<string | null> | null = null;
let authHandlers: {
  onRefreshed?: (accessToken: string, refreshToken: string) => void;
  onExpired?: () => void;
} = {};

export function configureAuthHandlers(handlers: typeof authHandlers) {
  authHandlers = handlers;
}

export function clearStoredTokens() {
  if (typeof window === "undefined") return;
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
}

async function tryRefreshToken(): Promise<string | null> {
  if (typeof window === "undefined") return null;
  if (refreshPromise) return refreshPromise;

  const storedRefresh = localStorage.getItem("refresh_token");
  if (!storedRefresh) {
    clearStoredTokens();
    authHandlers.onExpired?.();
    return null;
  }

  refreshPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: storedRefresh }),
      });
      if (!res.ok) return null;
      const data = (await res.json()) as {
        access_token?: string;
        refresh_token?: string;
      };
      if (!data.access_token) return null;
      const nextRefresh = data.refresh_token || storedRefresh;
      localStorage.setItem("access_token", data.access_token);
      localStorage.setItem("refresh_token", nextRefresh);
      authHandlers.onRefreshed?.(data.access_token, nextRefresh);
      return data.access_token;
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  const newToken = await refreshPromise;
  if (!newToken) {
    clearStoredTokens();
    authHandlers.onExpired?.();
  }
  return newToken;
}

function shouldAttemptRefresh(path: string): boolean {
  return !path.startsWith("/auth/login") && !path.startsWith("/auth/refresh");
}

async function send(
  path: string,
  options: RequestInit,
  token?: string,
  retried = false
): Promise<Response> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (typeof options.body === "string") headers.set("Content-Type", "application/json");

  const res = await fetch(`${API_BASE}/api/v1${path}`, { ...options, headers }).catch(() => {
    throw new ApiError("Không kết nối được máy chủ. Bạn kiểm tra mạng rồi thử lại.", 0);
  });

  if (res.status === 401 && !retried && shouldAttemptRefresh(path)) {
    const refreshed = await tryRefreshToken();
    if (refreshed) {
      return send(path, options, refreshed, true);
    }
  }

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw toApiError(res.status, body?.detail);
  }
  return res;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string
): Promise<T> {
  const res = await send(path, options, token);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

/** Tải một file (PowerPoint, video, ảnh trang). */
export async function apiFetchBlob(path: string, token: string): Promise<Blob> {
  const res = await send(path, {}, token);
  return res.blob();
}

/** Thân JSON cho POST, PUT, PATCH. */
export function json(method: "POST" | "PUT" | "PATCH", body: unknown): RequestInit {
  return { method, body: JSON.stringify(body) };
}

/** Thân multipart. Trường để trống thì không gửi; mảng Blob được append lặp theo cùng key. */
export function form(
  fields: Record<string, string | number | Blob | Blob[] | undefined>
): RequestInit {
  const data = new FormData();
  for (const [key, value] of Object.entries(fields)) {
    if (value === undefined || value === "") continue;
    if (Array.isArray(value)) {
      for (const item of value) data.append(key, item);
      continue;
    }
    data.append(key, typeof value === "number" ? String(value) : value);
  }
  return { method: "POST", body: data };
}
