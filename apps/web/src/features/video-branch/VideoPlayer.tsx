"use client";

/** Phát video bằng URL có hạn. Hết hạn giữa chừng thì xin URL mới và phát tiếp đúng chỗ. */
import React, { useRef, useState } from "react";
import { errorMessage } from "@/lib/api";
import { Alert, Button } from "@/ui";

/** Phát được chừng này giây sau khi xin URL mới thì coi là file không hỏng. */
const HEALTHY_SECONDS = 5;

export interface VideoPlayerProps {
  /** Chỉ dùng lúc mở. Bài tải lại có URL khác thì vẫn giữ URL đang phát, để không chạy lại từ đầu. */
  initialUrl: string;
  getFreshUrl: () => Promise<string | null>;
}

export function VideoPlayer({ initialUrl, getFreshUrl }: VideoPlayerProps) {
  const [source, setSource] = useState({ url: initialUrl, attempt: 0 });
  const [failure, setFailure] = useState("");
  /** Chỗ cần phát tiếp, giữ tới khi video mới mở được. */
  const resume = useRef({ time: 0, playing: false });
  /** Giây mà lần tự xin URL gần nhất xảy ra; null là được tự xin tiếp. */
  const refreshedAt = useRef<number | null>(null);

  const refresh = async () => {
    setFailure("");
    try {
      const url = await getFreshUrl();
      if (url) setSource((prev) => ({ url, attempt: prev.attempt + 1 }));
      else setFailure("Không tìm thấy video của bài này.");
    } catch (error) {
      setFailure(errorMessage(error));
    }
  };

  const handleError = (video: HTMLVideoElement) => {
    resume.current = {
      time: video.currentTime || resume.current.time,
      playing: !video.paused || resume.current.playing,
    };
    // Vừa xin URL mới mà vẫn lỗi thì không phải do hết hạn: dừng lại, để giáo viên tự thử.
    if (refreshedAt.current !== null) {
      setFailure("Không phát được video. Bạn thử lại sau ít phút.");
      return;
    }
    refreshedAt.current = resume.current.time;
    refresh();
  };

  const handleLoaded = (video: HTMLVideoElement) => {
    const { time, playing } = resume.current;
    resume.current = { time: 0, playing: false };
    if (time > 0) video.currentTime = time;
    // Trình duyệt có thể chặn tự phát; khi đó giáo viên bấm phát.
    if (playing) video.play().catch(() => {});
  };

  const handleTimeUpdate = (video: HTMLVideoElement) => {
    if (refreshedAt.current !== null && video.currentTime > refreshedAt.current + HEALTHY_SECONDS) {
      refreshedAt.current = null;
    }
  };

  return (
    <div className="space-y-2">
      <video
        // Tạo lại thẻ video ở mỗi lần thử, kể cả khi URL mới trùng URL cũ.
        key={source.attempt}
        src={source.url}
        onError={(event) => handleError(event.currentTarget)}
        onLoadedMetadata={(event) => handleLoaded(event.currentTarget)}
        onTimeUpdate={(event) => handleTimeUpdate(event.currentTarget)}
        controls
        className="aspect-video w-full rounded-xl"
      />
      {failure && (
        <Alert variant="danger">
          <p>{failure}</p>
          <Button type="button" variant="secondary" className="mt-2" onClick={refresh}>
            Thử lại
          </Button>
        </Alert>
      )}
    </div>
  );
}
