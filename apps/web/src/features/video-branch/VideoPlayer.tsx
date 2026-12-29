"use client";

/** Phát video bằng URL có hạn. Hết hạn giữa chừng thì xin URL mới và phát tiếp đúng chỗ. */
import React, { useEffect, useImperativeHandle, useRef, useState } from "react";
import type { VideoChapter } from "@lecture/design-system";
import { errorMessage } from "@/lib/api/base";
import { SharedVideoError } from "@/lib/api/share";
import { Alert, RetryButton } from "@/ui";
import { PlayerShell } from "./PlayerShell";
import { scenesFromChapters } from "./player-time";

/** Phát được chừng này giây sau khi xin URL mới thì coi là file không hỏng. */
const HEALTHY_SECONDS = 5;

export interface VideoPlayerProps {
  /** Chỉ dùng lúc mở. Bài tải lại có URL khác thì vẫn giữ URL đang phát, để không chạy lại từ đầu. */
  initialUrl: string;
  getFreshUrl: () => Promise<string | null>;
  /** Tốc độ vừa đổi, qua `setRate` hoặc menu có sẵn của trình duyệt. */
  onRateChange?: (rate: number) => void;
  handle?: React.Ref<VideoPlayerHandle>;
  /**
   * Mốc các phần: có thì dùng khung điều khiển riêng, chia thanh thời gian theo cảnh.
   * Trang học sinh bỏ trống để giữ nút có sẵn của trình duyệt, chắc chắn chạy được trong Zalo.
   */
  chapters?: readonly VideoChapter[];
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
  chapters,
}: VideoPlayerProps) {
  const [source, setSource] = useState({ url: initialUrl, attempt: 0 });
  const [failure, setFailure] = useState({ message: "", waitSeconds: 0 });
  const videoRef = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  /** Chỗ cần phát tiếp, giữ tới khi video mới mở được. */
  const resume = useRef({ time: 0, playing: false });
  /** Tốc độ người xem đang dùng, để đặt lại khi phải tạo lại thẻ video. */
  const rate = useRef(1);
  /** Mốc để đếm HEALTHY_SECONDS sau lần tự xin URL gần nhất; null là được tự xin tiếp. */
  const refreshedAt = useRef<number | null>(null);

  // Sự kiện timeupdate chỉ có khoảng 4 lần mỗi giây, nên lúc phát thì đọc theo từng khung hình.
  useEffect(() => {
    if (!chapters || !playing) return;
    let request = requestAnimationFrame(function follow() {
      if (videoRef.current) setTime(videoRef.current.currentTime);
      request = requestAnimationFrame(follow);
    });
    return () => cancelAnimationFrame(request);
  }, [chapters, playing]);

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
    setDuration(video.duration);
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

  const toggle = () => {
    const video = videoRef.current;
    if (!video) return;
    if (video.paused) video.play().catch(() => {});
    else video.pause();
  };

  const seek = (seconds: number) => {
    if (!videoRef.current) return;
    videoRef.current.currentTime = seconds;
    setTime(seconds);
  };

  const video = (
    <video
      // Tạo lại thẻ video ở mỗi lần thử, kể cả khi URL mới trùng URL cũ.
      key={source.attempt}
      ref={videoRef}
      src={source.url}
      onError={(event) => {
        setPlaying(false);
        setDuration(0);
        handleError(event.currentTarget);
      }}
      onLoadedMetadata={(event) => handleLoaded(event.currentTarget)}
      onTimeUpdate={(event) => handleTimeUpdate(event.currentTarget)}
      onSeeked={(event) => setTime(event.currentTarget.currentTime)}
      onPlay={() => setPlaying(true)}
      onPause={() => setPlaying(false)}
      onRateChange={(event) => handleRateChange(event.currentTarget)}
      controls={!chapters}
      // Điện thoại: phát ngay trong trang, và chỉ tải phần đầu cho tới khi bấm phát.
      playsInline
      preload="metadata"
      aria-label="Video bài giảng"
      className={`aspect-video w-full ${chapters ? "bg-black" : "rounded-xl"}`}
    />
  );

  return (
    <div className={chapters ? "flex flex-col gap-2 lg:min-h-56 lg:flex-1" : "space-y-2"}>
      {chapters ? (
        <PlayerShell
          scenes={scenesFromChapters(chapters, duration)}
          time={time}
          playing={playing}
          ready={duration > 0}
          onToggle={toggle}
          onSeek={seek}
        >
          {video}
        </PlayerShell>
      ) : (
        video
      )}
      {failure.message && (
        <Alert variant="danger">
          <p className="text-sm">{failure.message}</p>
          <RetryButton waitSeconds={failure.waitSeconds} onClick={refresh} />
        </Alert>
      )}
    </div>
  );
}
