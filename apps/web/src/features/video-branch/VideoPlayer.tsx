"use client";

/** Phát video bằng URL có hạn. Hết hạn giữa chừng thì xin URL mới và phát tiếp đúng chỗ. */
import React, { useImperativeHandle, useRef, useState } from "react";
import { errorMessage } from "@/lib/api/base";
import { SharedVideoError } from "@/lib/api/share";
import { Alert, RetryButton } from "@/ui";

/** Phát được chừng này giây sau khi xin URL mới thì coi là file không hỏng. */
const HEALTHY_SECONDS = 5;

export interface VideoPlayerProps {
  /** Chỉ dùng lúc mở. Bài tải lại có URL khác thì vẫn giữ URL đang phát, để không chạy lại từ đầu. */
  initialUrl: string;
  getFreshUrl: () => Promise<string | null>;
  /** Tốc độ vừa đổi, qua `setRate` hoặc menu có sẵn của trình duyệt. */
  onRateChange?: (rate: number) => void;
  handle?: React.Ref<VideoPlayerHandle>;
}

export interface VideoPlayerHandle {
  /** Nhảy tới giây này rồi phát. */
  seekTo: (seconds: number) => void;
  setRate: (rate: number) => void;
}

export function VideoPlayer({
  initialUrl,
  getFreshUrl,
  onRateChange,
  handle,
}: VideoPlayerProps) {
  const [source, setSource] = useState({ url: initialUrl, attempt: 0 });
  const [failure, setFailure] = useState({ message: "", waitSeconds: 0 });
  const videoRef = useRef<HTMLVideoElement>(null);
  /** Chỗ cần phát tiếp, giữ tới khi video mới mở được. */
  const resume = useRef({ time: 0, playing: false });
  /** Tốc độ người xem đang dùng, để đặt lại khi phải tạo lại thẻ video. */
  const rate = useRef(1);
  /** Mốc để đếm HEALTHY_SECONDS sau lần tự xin URL gần nhất; null là được tự xin tiếp. */
  const refreshedAt = useRef<number | null>(null);

  const fail = (message: string, waitSeconds = 0) => setFailure({ message, waitSeconds });

  useImperativeHandle(handle, () => ({
    setRate: (next) => {
      if (videoRef.current) videoRef.current.playbackRate = next;
    },
    seekTo: (seconds) => {
      const video = videoRef.current;
      if (!video) return;
      video.scrollIntoView({ block: "nearest" });
      // Chưa mở được video (đang tải hoặc đang lỗi) thì nhớ lại, mở xong mới nhảy.
      if (video.error || video.readyState === 0) {
        resume.current = { time: seconds, playing: true };
      } else {
        video.currentTime = seconds;
      }
      if (!video.error) video.play().catch(() => {});
    },
  }));

  const refresh = async () => {
    fail("");
    try {
      const url = await getFreshUrl();
      if (url) setSource((prev) => ({ url, attempt: prev.attempt + 1 }));
      else fail("Không tìm thấy video của bài này.");
    } catch (error) {
      fail(errorMessage(error), error instanceof SharedVideoError ? error.retryAfter : 0);
    }
  };

  const handleError = (video: HTMLVideoElement) => {
    resume.current = {
      time: video.currentTime || resume.current.time,
      playing: !video.paused || resume.current.playing,
    };
    // Vừa xin URL mới mà vẫn lỗi thì không phải do hết hạn: dừng lại, để người xem tự thử.
    if (refreshedAt.current !== null) {
      fail("Không phát được video. Bạn thử lại sau ít phút.");
      return;
    }
    refreshedAt.current = resume.current.time;
    refresh();
  };

  const handleLoaded = (video: HTMLVideoElement) => {
    const { time, playing } = resume.current;
    resume.current = { time: 0, playing: false };
    video.playbackRate = rate.current;
    if (time > 0) video.currentTime = time;
    // Trình duyệt có thể chặn tự phát; khi đó người xem bấm phát.
    if (playing) video.play().catch(() => {});
  };

  const handleTimeUpdate = (video: HTMLVideoElement) => {
    if (refreshedAt.current === null) return;
    // Người xem nhảy về trước mốc thì đếm lại từ chỗ mới.
    if (video.currentTime < refreshedAt.current) refreshedAt.current = video.currentTime;
    if (video.currentTime > refreshedAt.current + HEALTHY_SECONDS) refreshedAt.current = null;
  };

  const handleRateChange = (video: HTMLVideoElement) => {
    rate.current = video.playbackRate;
    onRateChange?.(video.playbackRate);
  };

  return (
    <div className="space-y-2">
      <video
        // Tạo lại thẻ video ở mỗi lần thử, kể cả khi URL mới trùng URL cũ.
        key={source.attempt}
        ref={videoRef}
        src={source.url}
        onError={(event) => handleError(event.currentTarget)}
        onLoadedMetadata={(event) => handleLoaded(event.currentTarget)}
        onTimeUpdate={(event) => handleTimeUpdate(event.currentTarget)}
        onRateChange={(event) => handleRateChange(event.currentTarget)}
        controls
        // Điện thoại: phát ngay trong trang, và chỉ tải phần đầu cho tới khi bấm phát.
        playsInline
        preload="metadata"
        aria-label="Video bài giảng"
        className="aspect-video w-full rounded-xl"
      />
      {failure.message && (
        <Alert variant="danger">
          <p className="text-sm">{failure.message}</p>
          <RetryButton waitSeconds={failure.waitSeconds} onClick={refresh} />
        </Alert>
      )}
    </div>
  );
}
