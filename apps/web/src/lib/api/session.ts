/**
 * Cặp token đăng nhập lưu trong trình duyệt, dùng chung cho mọi tab. Nơi gọi API có thể còn giữ
 * access token cũ, nên token cũ chỉ cho biết "đang làm việc với tài khoản nào".
 */
const ACCESS = "access_token";
const REFRESH = "refresh_token";

export const getAccessToken = () => localStorage.getItem(ACCESS) ?? "";
export const getRefreshToken = () => localStorage.getItem(REFRESH) ?? "";

export function saveSession(tokens: { access_token: string; refresh_token: string }) {
  localStorage.setItem(ACCESS, tokens.access_token);
  localStorage.setItem(REFRESH, tokens.refresh_token);
}

export function clearSession() {
  localStorage.removeItem(ACCESS);
  localStorage.removeItem(REFRESH);
}

/** Mã tài khoản (sub) ghi trong token, "" nếu không đọc được. Chữ ký do máy chủ kiểm tra. */
export function accountOf(token: string): string {
  try {
    const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(payload)).sub ?? "";
  } catch {
    return "";
  }
}

/**
 * Phiên đang lưu còn là của tài khoản giữ `token` không. Xét cả hai token đang lưu, vì tab còn
 * chạy bản web cũ chỉ ghi đè access token. Token nào không đọc được thì bỏ qua.
 */
export function isSameSession(token: string): boolean {
  const stored = [getRefreshToken(), getAccessToken()].map(accountOf).filter(Boolean);
  const owner = accountOf(token) || stored[0];
  return stored.length > 0 && stored.every((account) => account === owner);
}

/** Access token mới nhất của cùng tài khoản; phiên đã đổi thì giữ nguyên token đang cầm. */
export function latestToken(token: string): string {
  return isSameSession(token) ? getAccessToken() || token : token;
}

/**
 * Đăng xuất, nhưng không xóa phiên mà tab khác vừa đăng nhập bằng tài khoản khác. Chưa có token
 * (chưa mở được phiên đã lưu) thì xóa luôn để đăng nhập lại từ đầu.
 */
export function endSession(token: string) {
  if (!token || isSameSession(token)) clearSession();
}
