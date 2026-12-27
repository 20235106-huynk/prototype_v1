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

export const ACCESS_TOKEN_KEY = "access_token";
export const REFRESH_TOKEN_KEY = "refresh_token";

export interface AuthHandlers {
  onTokensRefreshed?: (accessToken: string, refreshToken: string) => void;
  onAuthFailure?: () => void;
}

let authHandlers: AuthHandlers = {};
let refreshPromise: Promise<string | null> | null = null;
let authSessionVersion = 0;
let lastRefreshedToken: string | null = null;

function storage(): Storage | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function getStoredAccessToken(): string | null {
  return storage()?.getItem(ACCESS_TOKEN_KEY) ?? null;
}

export function getStoredRefreshToken(): string | null {
  return storage()?.getItem(REFRESH_TOKEN_KEY) ?? null;
}

export function storeAuthTokens(accessToken: string, refreshToken: string): void {
  authSessionVersion += 1;
  lastRefreshedToken = null;
  refreshPromise = null;
  storage()?.setItem(ACCESS_TOKEN_KEY, accessToken);
  storage()?.setItem(REFRESH_TOKEN_KEY, refreshToken);
}

export function clearAuthTokens(): void {
  authSessionVersion += 1;
  lastRefreshedToken = null;
  refreshPromise = null;
  storage()?.removeItem(ACCESS_TOKEN_KEY);
  storage()?.removeItem(REFRESH_TOKEN_KEY);
}

/** Đăng ký callback đồng bộ trạng thái phiên đăng nhập khi refresh thành công hoặc hết hạn. */
export function configureAuthHandlers(handlers: AuthHandlers): () => void {
  authHandlers = handlers;
  return () => {
    if (authHandlers === handlers) authHandlers = {};
  };
}

function isAuthExcludedPath(path: string): boolean {
  const pathname = path.split("?")[0];
  return pathname === "/auth/login" || pathname === "/auth/refresh";
}

function resolveRequestToken(token: string | undefined, retried: boolean): string | undefined {
  if (!token) return undefined;
  if (retried) return token;
  const stored = getStoredAccessToken();
  if (stored !== null) return stored;
  if (getStoredRefreshToken() !== null) return undefined;
  return token;
}

/**
 * Làm mới access_token bằng refresh_token theo cơ chế Single-Flight:
 * nhiều request gặp 401 cùng lúc sẽ dùng chung đúng một promise /auth/refresh.
 */
export function refreshAccessToken(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;

  const refreshToken = getStoredRefreshToken();
  if (!refreshToken) {
    clearAuthTokens();
    authHandlers.onAuthFailure?.();
    return Promise.resolve(null);
  }

  const startVersion = authSessionVersion;
  let currentPromise: Promise<string | null> | null = null;
  currentPromise = (async (): Promise<string | null> => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });

      if (authSessionVersion !== startVersion) return null;

      if (!res.ok) {
        clearAuthTokens();
        authHandlers.onAuthFailure?.();
        return null;
      }

      const data = (await res.json().catch(() => null)) as {
        access_token?: unknown;
        refresh_token?: unknown;
      } | null;

      if (authSessionVersion !== startVersion) return null;

      if (typeof data?.access_token !== "string" || !data.access_token) {
        clearAuthTokens();
        authHandlers.onAuthFailure?.();
        return null;
      }

      const nextAccess = data.access_token;
      const nextRefresh =
        typeof data.refresh_token === "string" && data.refresh_token
          ? data.refresh_token
          : refreshToken;

      storage()?.setItem(ACCESS_TOKEN_KEY, nextAccess);
      storage()?.setItem(REFRESH_TOKEN_KEY, nextRefresh);
      lastRefreshedToken = nextAccess;
      authHandlers.onTokensRefreshed?.(nextAccess, nextRefresh);
      return nextAccess;
    } catch {
      if (authSessionVersion === startVersion) {
        clearAuthTokens();
        authHandlers.onAuthFailure?.();
      }
      return null;
    } finally {
      if (refreshPromise === currentPromise) {
        refreshPromise = null;
      }
    }
  })();

  refreshPromise = currentPromise;
  return currentPromise;
}

async function send(
  path: string,
  options: RequestInit,
  token?: string,
  retried = false
): Promise<Response> {
  const effectiveToken = resolveRequestToken(token, retried);
  const headers = new Headers(options.headers);
  if (effectiveToken) headers.set("Authorization", `Bearer ${effectiveToken}`);
  if (typeof options.body === "string") headers.set("Content-Type", "application/json");

  const res = await fetch(`${API_BASE}/api/v1${path}`, { ...options, headers }).catch(() => {
    throw new ApiError("Không kết nối được máy chủ. Bạn kiểm tra mạng rồi thử lại.", 0);
  });

  if (res.status === 401 && !retried && !isAuthExcludedPath(path) && token) {
    const storedAccess = getStoredAccessToken();
    const nextToken =
      storedAccess && storedAccess === lastRefreshedToken && storedAccess !== effectiveToken
        ? storedAccess
        : await refreshAccessToken();
    if (nextToken) {
      return send(path, options, nextToken, true);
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
