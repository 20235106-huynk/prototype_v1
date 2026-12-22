/** Dành cho học sinh: không gửi token đăng nhập. */
import type { SharedVideo } from "@lecture/design-system";
import { apiFetch } from "./client";

// TODO(PR-FE-15): Trang /s/[token] gọi hàm này.
export function getSharedVideo(shareToken: string) {
  return apiFetch<SharedVideo>(`/share/${encodeURIComponent(shareToken)}`);
}
