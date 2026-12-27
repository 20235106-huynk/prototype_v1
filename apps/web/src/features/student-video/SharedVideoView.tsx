"use client";

/** Trang học sinh: tên bài, video, tốc độ phát và các phần để nhảy tới. */
import React, { useCallback, useEffect, useRef, useState } from "react";
import type { SharedVideo } from "@lecture/design-system";
import { VideoPlayer, type VideoPlayerHandle } from "@/features/video-branch/VideoPlayer";
import { errorMessage } from "@/lib/api/base";
import { getSharedVideo, SharedVideoError } from "@/lib/api/share";
import { Alert, RetryButton } from "@/ui";
import { ChapterList } from "./ChapterList";

const RATES = [0.75, 1, 1.25, 1.5];

type State =
  | { status: "loading" }
  | { status: "ready"; video: SharedVideo }
  | { status: "disabled" }
  | { status: "failed"; message: string; waitSeconds: number };

function isDisabledLink(error: unknown): boolean {
  return error instanceof SharedVideoError && error.status === 404;
}

export function SharedVideoView({ token }: { token: string }) {
  const [state, setState] = useState<State>({ status: "loading" });
  const [rate, setRate] = useState(1);
  const player = useRef<VideoPlayerHandle>(null);

  const load = useCallback(async () => {
    setState({ status: "loading" });
    try {
      setState({ status: "ready", video: await getSharedVideo(token) });
    } catch (error) {
      if (isDisabledLink(error)) return setState({ status: "disabled" });
      setState({
        status: "failed",
        message: errorMessage(error),
        waitSeconds: error instanceof SharedVideoError ? error.retryAfter : 0,
      });
    }
  }, [token]);

  useEffect(() => {
    load();
  }, [load]);

  /** URL video hết hạn: xin lại. Giáo viên đã tắt link thì chuyển sang màn báo. */
  const getFreshUrl = async () => {
    try {
      return (await getSharedVideo(token)).video_url;
    } catch (error) {
      if (isDisabledLink(error)) setState({ status: "disabled" });
      throw error;
    }
  };

  // Menu của trình duyệt có tốc độ ngoài danh sách (ví dụ 2x): thêm vào để ô chọn hiện đúng.
  const rates = RATES.includes(rate) ? RATES : [...RATES, rate].sort((a, b) => a - b);

  return (
    <main className="mx-auto max-w-3xl space-y-4 p-4 text-base">
      {state.status === "loading" && <p role="status">Đang mở video…</p>}
      {state.status === "disabled" && (
        <Alert variant="warning">
          <h1 className="text-lg font-semibold">Link không còn hoạt động</h1>
          <p className="text-base">Bạn hỏi lại thầy cô để lấy link mới nhé.</p>
        </Alert>
      )}
      {state.status === "failed" && (
        <Alert variant="danger">
          <p className="text-base">{state.message}</p>
          <RetryButton waitSeconds={state.waitSeconds} onClick={load} />
        </Alert>
      )}
      {state.status === "ready" && (
        <>
          <h1 className="text-xl font-bold">{state.video.title}</h1>
          <VideoPlayer
            handle={player}
            initialUrl={state.video.video_url}
            getFreshUrl={getFreshUrl}
            onRateChange={setRate}
          />
          <label className="flex items-center gap-3">
            Tốc độ phát
            <select
              value={rate}
              onChange={(event) => player.current?.setRate(Number(event.target.value))}
              className="min-h-11 rounded-xl border border-border bg-surface-elevated px-3"
            >
              {rates.map((value) => (
                <option key={value} value={value}>
                  {value}x
                </option>
              ))}
            </select>
          </label>
          <ChapterList
            chapters={state.video.chapters}
            onSelect={(seconds) => player.current?.seekTo(seconds)}
          />
        </>
      )}
    </main>
  );
}
