"use client";

/** Xem, tải và chia sẻ video đã làm; kèm nút làm video đặt ở đầu màn hình Video. */
import React, { useEffect, useRef, useState } from "react";
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, FieldLabel, Input } from "@/ui";
import { VideoPlayer } from "./VideoPlayer";

export interface VideoPanelProps {
  videoId: string | null;
  /** URL có hạn, đổi mỗi lần tải lại bài. */
  videoUrl: string | null;
  /** Xin URL mới khi URL đang phát hết hạn. */
  getFreshVideoUrl: () => Promise<string | null>;
  videoOutdated: boolean;
  /** true khi video đã có và không có thay đổi nào so với lần dựng trước. */
  videoCurrent: boolean;
  /** null nghĩa là link chia sẻ đang tắt. */
  shareToken: string | null;
  onShareChange: (enabled: boolean) => void;
  onDownload: () => void;
}

export function BuildVideoButton({
  hasVideo,
  cost,
  disabled,
  onClick,
}: {
  hasVideo: boolean;
  cost: number | null;
  /** true khi còn slide thiếu lời đọc, lời đọc đã cũ hoặc video đang mới nhất. */
  disabled: boolean;
  onClick: () => void;
}) {
  return (
    <Button type="button" disabled={disabled} onClick={onClick}>
      {hasVideo ? "Cập nhật video" : "Làm video"}
      {cost !== null && ` (${cost} credit)`}
    </Button>
  );
}

export function VideoPanel({
  videoId,
  videoUrl,
  getFreshVideoUrl,
  videoOutdated,
  videoCurrent,
  shareToken,
  onShareChange,
  onDownload,
}: VideoPanelProps) {
  const [copyState, setCopyState] = useState<"idle" | "copied" | "fallback">("idle");
  const linkInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setCopyState("idle");
  }, [shareToken]);

  const shareUrl = shareToken ? `${window.location.origin}/s/${shareToken}` : "";

  const copyLink = async () => {
    if (!shareUrl) return;
    try {
      if (!navigator.clipboard?.writeText) {
        throw new Error("no_clipboard");
      }
      await navigator.clipboard.writeText(shareUrl);
      setCopyState("copied");
    } catch {
      linkInput.current?.focus();
      linkInput.current?.select();
      setCopyState("fallback");
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Video gửi học sinh</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {videoOutdated && <Alert variant="warning">Video đang là bản cũ.</Alert>}
        {videoUrl && (
          <VideoPlayer key={videoId} initialUrl={videoUrl} getFreshUrl={getFreshVideoUrl} />
        )}
        {shareToken && (
          <div className="space-y-1.5">
            <FieldLabel htmlFor="share-link">Link cho học sinh</FieldLabel>
            <div className="flex flex-wrap items-center gap-2">
              <Input
                ref={linkInput}
                id="share-link"
                readOnly
                value={shareUrl}
                onClick={(e) => e.currentTarget.select()}
                className="min-w-0 flex-1"
              />
              <Button type="button" variant="secondary" onClick={copyLink}>
                {copyState === "copied" ? "Đã sao chép" : "Sao chép link"}
              </Button>
            </div>
            {copyState === "fallback" && (
              <p className="text-xs text-fg-muted">
                Không sao chép tự động được, hãy bấm Ctrl+C để chép link đã chọn.
              </p>
            )}
          </div>
        )}
        <div className="flex flex-wrap items-center gap-2">
          {videoUrl && videoCurrent && (
            <span className="text-sm text-fg-muted">Video đang là bản mới nhất.</span>
          )}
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
