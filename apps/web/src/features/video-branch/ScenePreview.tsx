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
  type SceneSegment,
} from "@lecture/design-system/video/timeline";
import { Button } from "@/ui";
import { remapFrameForTimeline } from "./preview-frame";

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
  /** Gọi trước khi bắt đầu phát (ví dụ làm mới URL giọng đã quá hạn). */
  onBeforePlay?: () => void;
  handle?: React.Ref<ScenePreviewHandle>;
  /**
   * Slide tĩnh, phủ lên khung khi đang dừng đúng đầu cảnh: lúc đó chữ trong video chưa bay vào
   * nên khung gần như trống.
   */
  renderPoster?: (slideId: string) => React.ReactNode;
}

function formatTime(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

// Từ cỡ lg, khung 16:9 lấy trọn phần chiều cao còn trống mà không vượt chiều rộng cột.
const FRAME_AREA =
  "flex items-center justify-center lg:min-h-28 lg:flex-1 lg:[container-type:size]";
// Màn hình hẹp: chừa khoảng 42rem cho các phần khác, nhưng không nhỏ hơn 18rem.
const FRAME_SIZE =
  "w-[max(18rem,min(100%,calc((100dvh-42rem)*16/9)))] lg:w-[min(100cqw,calc(100cqh*16/9))]";

/**
 * Khung xem trước video bằng Remotion Player chạy phía trình duyệt.
 */
export function ScenePreview({
  deck,
  options = DEFAULT_RENDER_OPTIONS,
  onActiveSlideChange,
  onBeforePlay,
  handle,
  renderPoster,
}: ScenePreviewProps) {
  const playerRef = useRef<PlayerRef | null>(null);
  const activeSlideIdRef = useRef<string | null>(null);
  const onActiveSlideChangeRef = useRef(onActiveSlideChange);
  onActiveSlideChangeRef.current = onActiveSlideChange;
  const onBeforePlayRef = useRef(onBeforePlay);
  onBeforePlayRef.current = onBeforePlay;
  const isReadyRef = useRef(false);
  const pendingSeekRef = useRef<{ target: number | string; play?: boolean } | null>(null);
  const [isReady, setIsReady] = useState(false);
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
  const prevSegmentsRef = useRef<SceneSegment[]>(segments);
  const currentFrameRef = useRef(0);
  if (activeSlideIdRef.current === null && segments.length > 0) {
    activeSlideIdRef.current = segments[0].slideId;
  }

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

  // Giữ khung xem trước ở đúng cảnh đang xem khi thời lượng hoặc danh sách cảnh thay đổi.
  // Không gọi notifyActiveSlide để việc đổi thời lượng hoặc ẩn cảnh không làm nhảy lựa chọn.
  useEffect(() => {
    const prevSegments = prevSegmentsRef.current;
    prevSegmentsRef.current = segments;

    if (totalFrames === 0) {
      activeSlideIdRef.current = null;
      isReadyRef.current = false;
      pendingSeekRef.current = null;
      currentFrameRef.current = 0;
      setIsReady(false);
      setCurrentFrame(0);
      setIsPlaying(false);
      return;
    }

    if (prevSegments === segments) return;

    const baseFrame = playerRef.current?.getCurrentFrame() ?? currentFrameRef.current;
    const nextFrame = remapFrameForTimeline({
      prevSegments,
      nextSegments: segments,
      currentFrame: baseFrame,
      activeSlideId: activeSlideIdRef.current,
    });

    currentFrameRef.current = nextFrame;
    setCurrentFrame(nextFrame);
    if (isReadyRef.current && playerRef.current && nextFrame !== baseFrame) {
      playerRef.current.seekTo(nextFrame);
    }
  }, [segments, totalFrames]);

  const seekToFrame = useCallback(
    (frame: number) => {
      if (totalFrames <= 0) return;
      const clamped = Math.max(0, Math.min(totalFrames - 1, Math.round(frame)));
      currentFrameRef.current = clamped;
      playerRef.current?.seekTo(clamped);
      setCurrentFrame(clamped);
      notifyActiveSlide(clamped);
    },
    [totalFrames, notifyActiveSlide]
  );

  const play = useCallback(() => {
    if (!isReadyRef.current) return;
    onBeforePlayRef.current?.();
    playerRef.current?.play();
  }, []);

  const pause = useCallback(() => {
    if (!isReadyRef.current) return;
    playerRef.current?.pause();
  }, []);

  const togglePlay = useCallback(() => {
    if (!isReadyRef.current) return;
    if (!isPlaying) {
      onBeforePlayRef.current?.();
    }
    playerRef.current?.toggle();
  }, [isPlaying]);

  const seekToScene = useCallback(
    (sceneIndexOrSlideId: number | string, shouldPlay?: boolean) => {
      if (!isReadyRef.current || !playerRef.current) {
        pendingSeekRef.current = { target: sceneIndexOrSlideId, play: shouldPlay };
        return;
      }
      const segment =
        typeof sceneIndexOrSlideId === "number"
          ? segments[sceneIndexOrSlideId]
          : segments.find((s) => s.slideId === sceneIndexOrSlideId);
      if (!segment) return;

      seekToFrame(segment.from);
      if (shouldPlay === true) {
        onBeforePlayRef.current?.();
        playerRef.current?.play();
      }
    },
    [segments, seekToFrame]
  );

  const handleReady = useCallback(() => {
    isReadyRef.current = true;
    setIsReady(true);
    const pending = pendingSeekRef.current;
    if (pending) {
      pendingSeekRef.current = null;
      seekToScene(pending.target, pending.play);
    }
  }, [seekToScene]);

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
      currentFrameRef.current = frame;
      setCurrentFrame(frame);
      // Chỉ đồng bộ cảnh đang chọn khi video đang phát; khi tạm dừng Player có thể tự kẹp frame.
      if (playerRef.current?.isPlaying()) {
        notifyActiveSlide(frame);
      }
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
      if (!isReadyRef.current) return;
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

  const posterScene =
    renderPoster && !isPlaying
      ? segments.find((segment) => segment.from === currentFrame)
      : undefined;

  if (segments.length === 0) {
    return (
      <div
        data-scene-preview="true"
        className="flex aspect-video w-full items-center justify-center rounded-xl border border-border bg-surface-muted p-6 text-sm text-fg-secondary"
      >
        Không có cảnh nào để xem trước.
      </div>
    );
  }

  const maxFrame = Math.max(0, totalFrames - 1);
  const displayFrame = Math.min(currentFrame, maxFrame);

  return (
    <div
      data-scene-preview="true"
      tabIndex={0}
      onKeyDown={handleKeyDown}
      className="flex flex-col gap-2 rounded-xl outline-none focus-visible:ring-2 focus-visible:ring-brand-text/60 lg:min-h-[10.5rem] lg:flex-1"
    >
      <div className={FRAME_AREA}>
        <div className={`relative overflow-hidden rounded-xl border border-border bg-surface-muted ${FRAME_SIZE}`}>
          {posterScene && (
            <div aria-hidden="true" inert className="pointer-events-none absolute inset-0 z-10">
              {renderPoster?.(posterScene.slideId)}
            </div>
          )}
          <ScenePreviewPlayer
            deck={deck}
            options={options}
            fps={DEFAULT_FPS}
            width={width}
            height={height}
            durationInFrames={totalFrames}
            playerRef={playerRef}
            onReady={handleReady}
            onFrameUpdate={handleFrameUpdate}
            onPlay={handlePlay}
            onPause={handlePause}
            onEnded={handleEnded}
          />
        </div>
      </div>

      <div className="flex items-center gap-3 rounded-xl border border-border bg-surface-elevated px-3 py-1.5">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={!isReady}
          onClick={togglePlay}
        >
          {isPlaying ? "Tạm dừng" : "Phát"}
        </Button>

        <input
          type="range"
          min={0}
          max={maxFrame}
          value={displayFrame}
          disabled={!isReady}
          onChange={(event) => seekToFrame(Number(event.target.value))}
          aria-label="Thanh tua video"
          className="min-w-0 flex-1 cursor-pointer accent-brand-text disabled:cursor-not-allowed disabled:opacity-50"
        />

        <span className="min-w-[5.5rem] text-right text-xs tabular-nums text-fg-secondary">
          {formatTime(displayFrame / DEFAULT_FPS)} / {formatTime(totalFrames / DEFAULT_FPS)}
        </span>
      </div>
    </div>
  );
}
