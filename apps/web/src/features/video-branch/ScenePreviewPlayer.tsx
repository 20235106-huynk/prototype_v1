"use client";

import React, { useEffect, useMemo, useRef } from "react";
import { Player, type PlayerRef } from "@remotion/player";
import type { RenderOptions, SlideDeckSpec } from "@lecture/design-system";
import { LectureComposition } from "@lecture/design-system/video";

export interface ScenePreviewPlayerProps {
  deck: SlideDeckSpec;
  options: RenderOptions;
  fps: number;
  width: number;
  height: number;
  durationInFrames: number;
  playerRef: React.RefObject<PlayerRef | null>;
  onReady?: () => void;
  onFrameUpdate?: (frame: number) => void;
  onPlay?: () => void;
  onPause?: () => void;
  onEnded?: () => void;
}

/**
 * Bao bọc Remotion Player phía trình duyệt để `ScenePreview` tải động (không chạy SSR).
 * Bọc bằng `React.memo` để tránh vẽ lại `<Player>` mỗi frame khi `ScenePreview` cập nhật thanh tua.
 */
const ScenePreviewPlayer = React.memo(function ScenePreviewPlayer({
  deck,
  options,
  fps,
  width,
  height,
  durationInFrames,
  playerRef,
  onReady,
  onFrameUpdate,
  onPlay,
  onPause,
  onEnded,
}: ScenePreviewPlayerProps) {
  // Giữ tham chiếu inputProps và style ổn định để Player không vẽ lại ở mỗi frame.
  const inputProps = useMemo(() => ({ deck, options }), [deck, options]);
  const playerStyle = useMemo(
    () => ({ width: "100%", aspectRatio: `${width} / ${height}` }),
    [width, height]
  );

  const callbacksRef = useRef({ onReady, onFrameUpdate, onPlay, onPause, onEnded });
  callbacksRef.current = { onReady, onFrameUpdate, onPlay, onPause, onEnded };

  // Gắn sự kiện sau khi Player đã có mặt trong DOM và gỡ sạch khi tháo component.
  useEffect(() => {
    const player = playerRef.current;
    if (!player) return;

    const handleFrameUpdate = (event: { detail: { frame: number } }) => {
      callbacksRef.current.onFrameUpdate?.(event.detail.frame);
    };
    const handlePlay = () => {
      callbacksRef.current.onPlay?.();
    };
    const handlePause = () => {
      callbacksRef.current.onPause?.();
    };
    const handleEnded = () => {
      callbacksRef.current.onEnded?.();
    };

    player.addEventListener("frameupdate", handleFrameUpdate);
    player.addEventListener("play", handlePlay);
    player.addEventListener("pause", handlePause);
    player.addEventListener("ended", handleEnded);
    callbacksRef.current.onReady?.();

    return () => {
      player.removeEventListener("frameupdate", handleFrameUpdate);
      player.removeEventListener("play", handlePlay);
      player.removeEventListener("pause", handlePause);
      player.removeEventListener("ended", handleEnded);
    };
  }, [playerRef]);

  return (
    <Player
      ref={playerRef}
      component={
        LectureComposition as unknown as React.ComponentType<
          Record<string, unknown>
        >
      }
      inputProps={inputProps}
      durationInFrames={durationInFrames}
      fps={fps}
      compositionWidth={width}
      compositionHeight={height}
      controls={false}
      style={playerStyle}
    />
  );
});

export default ScenePreviewPlayer;
