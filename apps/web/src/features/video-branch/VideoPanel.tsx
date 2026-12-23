"use client";

/** Dựng, xem, tải và chia sẻ video của bài giảng. */
import React, { useState } from "react";
import { Alert, Button, Card, CardContent, CardHeader, CardTitle } from "@/ui";

export interface VideoPanelProps {
  videoId: string | null;
  /** URL có hạn, đổi mỗi lần tải lại bài. */
  videoUrl: string | null;
  videoOutdated: boolean;
  /** null nghĩa là link chia sẻ đang tắt. */
  shareToken: string | null;
  buildCost: number | null;
  /** false khi còn slide thiếu lời đọc hoặc lời đọc đã cũ. */
  canBuild: boolean;
  onBuild: () => void;
  onShareChange: (enabled: boolean) => void;
  onDownload: () => void;
}

export function VideoPanel({
  videoId,
  videoUrl,
  videoOutdated,
  shareToken,
  buildCost,
  canBuild,
  onBuild,
  onShareChange,
  onDownload,
}: VideoPanelProps) {
  // Giữ URL đang phát khi bài được tải lại, để video không chạy lại từ đầu.
  const [playing, setPlaying] = useState({ id: videoId, url: videoUrl });
  const playLatest = () => setPlaying({ id: videoId, url: videoUrl });
  if (playing.id !== videoId) playLatest();

  // TODO(PR-FE-14): Trước khi cập nhật video, hiện danh sách slide bị ảnh hưởng và phí lấy từ
  //   /estimate.
  return (
    <Card>
      <CardHeader>
        <CardTitle>Video gửi học sinh</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {videoOutdated && <Alert variant="warning">Video đang là bản cũ.</Alert>}
        {playing.url && (
          <video
            src={playing.url}
            onError={playLatest}
            controls
            className="aspect-video w-full rounded-xl"
          />
        )}
        {shareToken && (
          // TODO(PR-FE-14): Thêm nút sao chép link chia sẻ.
          <p className="break-all text-sm">
            Link cho học sinh: {window.location.origin}/s/{shareToken}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          <Button type="button" disabled={!canBuild} onClick={onBuild}>
            {videoUrl ? "Cập nhật video" : "Làm video"}
            {buildCost !== null && ` (${buildCost} credit)`}
          </Button>
          {videoUrl && (
            <Button type="button" variant="secondary" onClick={onDownload}>
              Tải video
            </Button>
          )}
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
