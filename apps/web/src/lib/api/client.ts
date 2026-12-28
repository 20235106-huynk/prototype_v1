import type { ConflictDetail } from "@lecture/design-system";
import { API_BASE, OFFLINE } from "./base";
import {
  clearSession,
  getAccessToken,
  getRefreshToken,
  isSameSession,
  saveSession,
} from "./session";

export { API_BASE, errorMessage } from "./base";

export interface ServerFieldError {
  type: string;
  loc: (string | number)[];
  msg: string;
  ctx?: Record<string, unknown>;
}

/** Lỗi máy chủ trả về. conflict chỉ có khi mã 409 kèm ConflictDetail. */
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public conflict: ConflictDetail | null = null,
    public fieldErrors: ServerFieldError[] | null = null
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
  if (status === 422) {
    const fieldErrors = Array.isArray(detail) ? (detail as ServerFieldError[]) : null;
    return new ApiError("Thông tin chưa hợp lệ, bạn kiểm tra lại.", status, null, fieldErrors);
  }
  return new ApiError(`Máy chủ đang gặp lỗi (mã ${status}). Bạn thử lại sau.`, status);
}

export const SESSION_EXPIRED = "Phiên đăng nhập đã hết hạn. Bạn đăng nhập lại.";
export const SESSION_CHANGED =
  "Bạn đã đăng xuất hoặc đổi tài khoản ở tab khác. Đăng nhập lại đúng tài khoản rồi thử lại.";
/** Làm mới token quá chừng này (ms) thì coi như lỗi mạng, để các request đang chờ không treo. */
const REFRESH_TIMEOUT = 10_000;

let notifyRejected = () => {};
/** Đăng ký việc cần làm khi máy chủ từ chối refresh token (token đã được xóa). */
export function onSessionRejected(listener: () => void) {
  notifyRejected = listener;
}

/** Một request, không tự làm mới token. */
async function request(path: string, options: RequestInit, token?: string): Promise<Response> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (typeof options.body === "string") headers.set("Content-Type", "application/json");

  const res = await fetch(`${API_BASE}/api/v1${path}`, { ...options, headers }).catch(() => {
    throw new ApiError(OFFLINE, 0);
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw toApiError(res.status, body?.detail);
  }
  return res;
}

/**
 * Đổi refresh token lấy cặp mới. Chỉ xóa phiên khi máy chủ từ chối (401/403); mất mạng, 429, 5xx
 * thì giữ nguyên để thử lại. Trong lúc chờ, tab khác có thể đã đổi phiên: khi đó không đụng vào.
 */
async function requestNewTokens(): Promise<void> {
  const used = getRefreshToken();
  try {
    // Phiên lưu từ trước khi có refresh token thì không làm mới được.
    if (!used) throw new ApiError(SESSION_EXPIRED, 401);
    const res = await request("/auth/refresh", {
      ...json("POST", { refresh_token: used }),
      signal: AbortSignal.timeout(REFRESH_TIMEOUT),
    });
    const tokens = await res.json().catch(() => {
      throw new ApiError(OFFLINE, 0);
    });
    if (getRefreshToken() === used) saveSession(tokens);
  } catch (err) {
    if (!(err instanceof ApiError && (err.status === 401 || err.status === 403))) throw err;
    if (getRefreshToken() !== used) return;
    clearSession();
    notifyRejected();
    throw new ApiError(SESSION_EXPIRED, 401);
  }
}

let refreshing: Promise<void> | null = null;

/** Nhiều request cùng gặp 401 thì chỉ làm mới một lần. */
function refreshSession(): Promise<void> {
  refreshing ??= requestNewTokens().finally(() => (refreshing = null));
  return refreshing;
}

/** Token để gửi thay cho `token` mà nơi gọi đang giữ; không bao giờ là của tài khoản khác. */
function tokenFor(token: string): string {
  if (!isSameSession(token)) throw new ApiError(SESSION_CHANGED, 401);
  return getAccessToken() || token;
}

/**
 * Request có đăng nhập: gặp 401 thì làm mới token rồi gửi lại đúng một lần. Hủy bằng signal trong
 * lúc làm mới thì vẫn chờ làm mới xong (tối đa REFRESH_TIMEOUT), nhưng không gửi lại.
 */
async function send(path: string, options: RequestInit, token?: string): Promise<Response> {
  if (!token) return request(path, options);
  const used = tokenFor(token);
  try {
    return await request(path, options, used);
  } catch (err) {
    if (!(err instanceof ApiError && err.status === 401)) throw err;
    // Token đã khác tức là request hoặc tab khác vừa làm mới: gửi lại luôn.
    if (tokenFor(token) === used) await refreshSession();
    return request(path, options, tokenFor(token));
  }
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
