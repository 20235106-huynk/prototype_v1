/** Trang học sinh mở bằng link chia sẻ để xem video, không cần đăng nhập. */
import React from "react";

export default function SharedVideoPage(_props: { params: Promise<{ token: string }> }) {
  // TODO(PR-FE-15): Lấy GET /share/{token}, hiện tên bài, video, mục lục thời gian `chapters` và
  //   chọn tốc độ phát 0.75x–1.5x; không đọc token đăng nhập. Link đã tắt thì hiện "Link không còn
  //   hoạt động".
  // TODO(PR-FE-15): Đặt noindex và Referrer-Policy: no-referrer để không lộ token.
  // TODO(PR-FE-15): URL video hết hạn khi đang xem thì xin lại và phát tiếp đúng chỗ.
  return <main className="p-8 text-center text-fg-muted">Tính năng đang được xây dựng.</main>;
}
