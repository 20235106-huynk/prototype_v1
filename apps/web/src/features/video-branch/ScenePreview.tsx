"use client";

import React, {
  useCallback,
  useEffect,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
} from "react";
import dynamic from "next/dynamic";
import type { PlayerRef } from "@remotion/player";
import {
  DEFAULT_RENDER_OPTIONS,
  type RenderOptions,
  type SlideDeckSpec,
} from "@lecture/design-system";
import {
  DEFAULT_FPS,
  buildSceneTimeline,
  findSceneAtFrame,
  totalTimelineFrames,
} from "@lecture/design-system/video/timeline";
import { Button } from "@/ui";

const ScenePreviewPlayer = dynamic(() => import("./ScenePreviewPlayer"), {
  ssr: false,
});

export interface ScenePreviewHandle {
  seekToScene: (sceneIndexOrSlideId: number | string, play?: boolean) => void;
  seekToFrame: (frame: number) => void;
  play: () => void;
  pause: () => void;
  togglePlay: () => void;
}

export interface ScenePreviewProps {
  deck: SlideDeckSpec;
  options?: RenderOptions;
  onActiveSlideChange?: (slideId: string, sceneIndex: number) => void;
  handle?: React.Ref<ScenePreviewHandle>;
}

function formatTime(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

/**
 * Khung xem trước video bằng Remotion Player chạy phía trình duyệt.
 */
export function ScenePreview({
  deck,
  options = DEFAULT_RENDER_OPTIONS,
  onActiveSlideChange,
  handle,
}: ScenePreviewProps) {
  const playerRef = useRef<PlayerRef | null>(null);
  const activeSlideIdRef = useRef<string | null>(null);
  const onActiveSlideChangeRef = useRef(onActiveSlideChange);
  onActiveSlideChangeRef.current = onActiveSlideChange;
  const [currentFrame, setCurrentFrame] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);

  const segments = useMemo(
    () => buildSceneTimeline(deck.slides, DEFAULT_FPS),
    [deck.slides]
  );
  const totalFrames = useMemo(
    () => totalTimelineFrames(segments),
    [segments]
  );

  const resolution = options.video.resolution;
  const width = resolution === "720p" ? 1280 : 1920;
  const height = resolution === "720p" ? 720 : 1080;

  const notifyActiveSlide = useCallback(
    (frame: number) => {
      const seg = findSceneAtFrame(segments, frame);
      if (seg && seg.slideId !== activeSlideIdRef.current) {
        activeSlideIdRef.current = seg.slideId;
        onActiveSlideChangeRef.current?.(seg.slideId, seg.index);
      }
    },
    [segments]
  );

  // Giữ khung hình hiện tại trong giới hạn khi danh sách cảnh thay đổi.
  useEffect(() => {
    if (totalFrames === 0) {
      activeSlideIdRef.current = null;
      setCurrentFrame(0);
      setIsPlaying(false);
      return;
    }
    setCurrentFrame((prev) => Math.min(prev, totalFrames - 1));
  }, [totalFrames]);

  const seekToFrame = useCallback(
    (frame: number) => {
      if (totalFrames <= 0) return;
      const clamped = Math.max(0, Math.min(totalFrames - 1, Math.round(frame)));
      playerRef.current?.seekTo(clamped);
      setCurrentFrame(clamped);
      notifyActiveSlide(clamped);
    },
    [totalFrames, notifyActiveSlide]
  );

  const play = useCallback(() => {
    playerRef.current?.play();
  }, []);

  const pause = useCallback(() => {
    playerRef.current?.pause();
  }, []);

  const togglePlay = useCallback(() => {
    playerRef.current?.toggle();
  }, []);

  const seekToScene = useCallback(
    (sceneIndexOrSlideId: number | string, shouldPlay?: boolean) => {
      const segment =
        typeof sceneIndexOrSlideId === "number"
          ? segments[sceneIndexOrSlideId]
          : segments.find((s) => s.slideId === sceneIndexOrSlideId);
      if (!segment) return;

      seekToFrame(segment.from);
      if (shouldPlay === true) {
        playerRef.current?.play();
      }
    },
    [segments, seekToFrame]
  );

  useImperativeHandle(
    handle,
    () => ({
      seekToScene,
      seekToFrame,
      play,
      pause,
      togglePlay,
    }),
    [seekToScene, seekToFrame, play, pause, togglePlay]
  );

  const handleFrameUpdate = useCallback(
    (frame: number) => {
      setCurrentFrame(frame);
      notifyActiveSlide(frame);
    },
    [notifyActiveSlide]
  );

  const handlePlay = useCallback(() => {
    setIsPlaying(true);
  }, []);

  const handlePause = useCallback(() => {
    setIsPlaying(false);
  }, []);

  const handleEnded = useCallback(() => {
    setIsPlaying(false);
  }, []);

  const handleKeyDown = useCallback(
    (event: React.KeyboardEvent<HTMLDivElement>) => {
      const target = event.target as HTMLElement | null;
      const tag = target?.tagName;
      // Bỏ qua khi con trỏ đang ở ô nhập liệu hoặc nút để tránh bấm Space phát rồi dừng ngay.
      if (
        tag === "INPUT" ||
        tag === "TEXTAREA" ||
        tag === "SELECT" ||
        tag === "BUTTON" ||
        target?.isContentEditable
      ) {
        return;
      }

      if (event.key === " " || event.code === "Space" || event.key.toLowerCase() === "k") {
        event.preventDefault();
        togglePlay();
        return;
      }

      if (event.key === "ArrowLeft") {
        event.preventDefault();
        const step = event.shiftKey ? 5 * DEFAULT_FPS : DEFAULT_FPS;
        const base = playerRef.current?.getCurrentFrame() ?? currentFrame;
        seekToFrame(base - step);
        return;
      }

      if (event.key === "ArrowRight") {
        event.preventDefault();
        const step = event.shiftKey ? 5 * DEFAULT_FPS : DEFAULT_FPS;
        const base = playerRef.current?.getCurrentFrame() ?? currentFrame;
        seekToFrame(base + step);
        return;
      }

      if (event.key === "Home") {
        event.preventDefault();
        seekToFrame(0);
        return;
      }

      if (event.key === "End") {
        event.preventDefault();
        seekToFrame(totalFrames - 1);
      }
    },
    [currentFrame, seekToFrame, togglePlay, totalFrames]
  );

  if (segments.length === 0) {
    return (
      <div className="flex aspect-video w-full items-center justify-center rounded-xl border border-border bg-surface-muted p-6 text-sm text-fg-secondary">
        Không có cảnh nào để xem trước.
      </div>
    );
  }

  const maxFrame = Math.max(0, totalFrames - 1);
  const displayFrame = Math.min(currentFrame, maxFrame);

  return (
    <div
      tabIndex={0}
      onKeyDown={handleKeyDown}
      className="space-y-3 rounded-xl outline-none focus-visible:ring-2 focus-visible:ring-brand/60"
    >
      <div className="overflow-hidden rounded-xl border border-border bg-black">
        <ScenePreviewPlayer
          deck={deck}
          options={options}
          fps={DEFAULT_FPS}
          width={width}
          height={height}
          durationInFrames={totalFrames}
          playerRef={playerRef}
          onFrameUpdate={handleFrameUpdate}
          onPlay={handlePlay}
          onPause={handlePause}
          onEnded={handleEnded}
        />
      </div>

      <div className="flex items-center gap-3 rounded-xl border border-border bg-surface-elevated px-3 py-2">
        <Button type="button" variant="secondary" size="sm" onClick={togglePlay}>
          {isPlaying ? "Tạm dừng" : "Phát"}
        </Button>

        <input
          type="range"
          min={0}
          max={maxFrame}
          value={displayFrame}
          onChange={(event) => seekToFrame(Number(event.target.value))}
          aria-label="Thanh tua video"
          className="flex-1 cursor-pointer accent-brand"
        />

        <span className="min-w-[5.5rem] text-right text-xs tabular-nums text-fg-secondary">
          {formatTime(displayFrame / DEFAULT_FPS)} / {formatTime(totalFrames / DEFAULT_FPS)}
        </span>
      </div>
    </div>
  );
}
