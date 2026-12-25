/** Phần dùng chung không dính tới đăng nhập, để trang học sinh không phải tải mã đăng nhập. */
export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export const OFFLINE = "Không kết nối được máy chủ. Bạn kiểm tra mạng rồi thử lại.";

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Đã xảy ra lỗi.";
}
