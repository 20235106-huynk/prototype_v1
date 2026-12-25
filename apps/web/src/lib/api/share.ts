/** Dành cho học sinh: gọi thẳng fetch để không tải mã đăng nhập, không gửi token hay cookie. */
import type { SharedVideo } from "@lecture/design-system";
import { API_BASE, OFFLINE } from "./base";

export class SharedVideoError extends Error {
  constructor(
    message: string,
    public status: number,
    /** Số giây máy chủ bảo chờ trước khi gọi lại (lỗi 429); 0 là không phải chờ. */
    public retryAfter = 0
  ) {
    super(message);
  }
}

export async function getSharedVideo(shareToken: string): Promise<SharedVideo> {
  const offline = () => {
    throw new SharedVideoError(OFFLINE, 0);
  };
  const res = await fetch(`${API_BASE}/api/v1/share/${encodeURIComponent(shareToken)}`, {
    cache: "no-store",
    credentials: "omit",
  }).catch(offline);
  if (res.ok) return res.json().catch(offline);
  if (res.status === 429) {
    const seconds = Number(res.headers.get("Retry-After")) || 60;
    throw new SharedVideoError("Nhiều bạn đang mở cùng lúc. Bạn chờ một chút.", 429, seconds);
  }
  if (res.status === 404) throw new SharedVideoError("Link không còn hoạt động.", 404);
  throw new SharedVideoError("Máy chủ đang gặp lỗi. Bạn thử lại sau.", res.status);
}
