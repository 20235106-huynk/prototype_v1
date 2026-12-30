"use client";

/** Gửi link cho học sinh và tải video đã làm. */
import React, { useEffect, useRef, useState } from "react";
import { Button, FieldLabel, Input } from "@/ui";

export function ShareVideo({
  shareToken,
  primary,
  onShareChange,
  onDownload,
}: {
  /** null nghĩa là link chia sẻ đang tắt. */
  shareToken: string | null;
  /** true khi gửi link là việc chính tiếp theo (video đã là bản mới nhất). */
  primary: boolean;
  onShareChange: (enabled: boolean) => void;
  onDownload: () => void;
}) {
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
    <section className="space-y-3 border-b border-border pb-4">
      <h3 className="text-sm font-semibold text-fg">Video gửi học sinh</h3>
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
        <Button
          type="button"
          size="sm"
          variant={primary && !shareToken ? "primary" : "secondary"}
          onClick={() => onShareChange(!shareToken)}
        >
          {shareToken ? "Tắt link chia sẻ" : "Bật link chia sẻ"}
        </Button>
        <Button type="button" size="sm" variant="secondary" onClick={onDownload}>
          Tải video
        </Button>
      </div>
    </section>
  );
}
