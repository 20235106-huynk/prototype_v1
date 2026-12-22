"use client";

/** Dựng, xem, tải và chia sẻ video của bài giảng. */
import React from "react";
import { Alert, Button, Card, CardContent, CardHeader, CardTitle } from "@/ui";

export interface VideoPanelProps {
  videoUrl: string | null;
  videoOutdated: boolean;
  /** null nghĩa là link chia sẻ đang tắt. */
  shareToken: string | null;
  buildCost: number;
  /** false khi còn slide thiếu lời đọc hoặc lời đọc đã cũ. */
  canBuild: boolean;
  onBuild: () => void;
  onShareChange: (enabled: boolean) => void;
}

export function VideoPanel({
  videoUrl,
  videoOutdated,
  shareToken,
  buildCost,
  canBuild,
  onBuild,
  onShareChange,
}: VideoPanelProps) {
  // TODO(PR-FE-14): Trước khi cập nhật video, hiện danh sách slide bị ảnh hưởng và phí lấy từ
  //   /estimate.
  return (
    <Card>
      <CardHeader>
        <CardTitle>Video gửi học sinh</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {videoOutdated && <Alert variant="warning">Video đang là bản cũ.</Alert>}
        {/* TODO(PR-FE-14): Thêm nút tải MP4 và nút sao chép link chia sẻ. */}
        {videoUrl && <video src={videoUrl} controls className="aspect-video w-full rounded-xl" />}
        <div className="flex gap-2">
          <Button type="button" disabled={!canBuild} onClick={onBuild}>
            {videoUrl ? "Cập nhật video" : "Dựng video"} ({buildCost} credits)
          </Button>
          {videoUrl && (
            <Button type="button" variant="secondary" onClick={() => onShareChange(!shareToken)}>
              {shareToken ? "Tắt link chia sẻ" : "Bật link chia sẻ"}
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
