/** Trang học sinh mở bằng link chia sẻ để xem video, không cần đăng nhập. */
import type { Metadata } from "next";
import React from "react";
import { SharedVideoView } from "@/features/student-video/SharedVideoView";

// Token nằm trong đường dẫn: không cho lập chỉ mục, không gửi Referer. Header tương ứng ở
// next.config.ts.
export const metadata: Metadata = {
  title: "Video bài học",
  description: "Video bài học thầy cô gửi cho bạn.",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export default async function SharedVideoPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  return <SharedVideoView token={token} />;
}
