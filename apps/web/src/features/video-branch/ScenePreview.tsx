"use client";

import React, {
  useCallback,
  useEffect,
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
import { PlayerShell } from "./PlayerShell";
import { remapFrameForTimeline } from "./preview-frame";

const ScenePreviewPlayer = dynamic(() => import("./ScenePreviewPlayer"), {
  ssr: false,
});

export interface ScenePreviewProps {
  deck: SlideDeckSpec;
  options?: RenderOptions;
  /** Gọi trước khi bắt đầu phát (ví dụ làm mới URL giọng đã quá hạn). */
  onBeforePlay?: () => void;
  /**
   * Slide tĩnh, phủ lên khung khi đang dừng đúng đầu cảnh: lúc đó chữ trong video chưa bay vào
   * nên khung gần như trống.
   */
  renderPoster?: (slideId: string) => React.ReactNode;
  /** Hình nhỏ của cảnh, hiện khi trỏ vào thanh thời gian. */
  renderThumbnail?: (slideId: string) => React.ReactNode;
}

/**
 * Khung xem trước video bằng Remotion Player chạy phía trình duyệt.
 */
export function ScenePreview({
  deck,
  options = DEFAULT_RENDER_OPTIONS,
  onBeforePlay,
  renderPoster,
  renderThumbnail,
}: ScenePreviewProps) {
  const playerRef = useRef<PlayerRef | null>(null);
  const activeSlideIdRef = useRef<string | null>(null);
  const onBeforePlayRef = useRef(onBeforePlay);
  onBeforePlayRef.current = onBeforePlay;
  const isReadyRef = useRef(false);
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
  const scenes = useMemo(
    () =>
      segments.map((segment) => ({
        title: deck.slides[segment.index].title,
        start: segment.from / DEFAULT_FPS,
        end: segment.endFrame / DEFAULT_FPS,
      })),
    [segments, deck.slides]
  );
  const prevSegmentsRef = useRef<SceneSegment[]>(segments);
  const currentFrameRef = useRef(0);
  if (activeSlideIdRef.current === null && segments.length > 0) {
    activeSlideIdRef.current = segments[0].slideId;
  }

  const resolution = options.video.resolution;
  const width = resolution === "720p" ? 1280 : 1920;
  const height = resolution === "720p" ? 720 : 1080;

  const rememberActiveSlide = useCallback(
    (frame: number) => {
      const seg = findSceneAtFrame(segments, frame);
      if (seg) activeSlideIdRef.current = seg.slideId;
    },
    [segments]
  );

  // Giữ khung xem trước ở đúng cảnh đang xem khi thời lượng hoặc danh sách cảnh thay đổi.
  useEffect(() => {
    const prevSegments = prevSegmentsRef.current;
    prevSegmentsRef.current = segments;

    if (totalFrames === 0) {
      activeSlideIdRef.current = null;
      isReadyRef.current = false;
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
      rememberActiveSlide(clamped);
    },
    [totalFrames, rememberActiveSlide]
  );

  const togglePlay = useCallback(() => {
    if (!isReadyRef.current) return;
    if (!isPlaying) {
      onBeforePlayRef.current?.();
    }
    playerRef.current?.toggle();
  }, [isPlaying]);

  const handleReady = useCallback(() => {
    isReadyRef.current = true;
    setIsReady(true);
  }, []);

  const handleFrameUpdate = useCallback(
    (frame: number) => {
      currentFrameRef.current = frame;
      setCurrentFrame(frame);
      // Chỉ ghi nhớ cảnh khi đang phát; khi tạm dừng Player có thể tự kẹp frame.
      if (playerRef.current?.isPlaying()) {
        rememberActiveSlide(frame);
      }
    },
    [rememberActiveSlide]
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

  return (
    <div data-scene-preview="true" className="flex flex-col lg:min-h-56 lg:flex-1">
      <PlayerShell
        scenes={scenes}
        time={currentFrame / DEFAULT_FPS}
        playing={isPlaying}
        ready={isReady}
        onToggle={togglePlay}
        onSeek={(seconds) => seekToFrame(seconds * DEFAULT_FPS)}
        renderThumbnail={
          renderThumbnail && ((index) => renderThumbnail(segments[index].slideId))
        }
      >
        <div className="relative">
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
      </PlayerShell>
    </div>
  );
}
