"use client";

/**
 * Khung trình phát dùng chung cho bản xem trước và video đã làm: hình ở trên, thanh thời gian chia
 * theo cảnh và nút phát ngay bên dưới, cùng chiều rộng. Nơi gọi giữ trạng thái phát.
 */
import React, { useEffect, useRef, useState } from "react";
import { formatTime } from "@/features/student-video/format-time";
import { playedShare, sceneIndexAt, timeForKey, type PlayerScene } from "./player-time";

export interface PlayerShellProps {
  /** Phần hình, phải tự giữ tỉ lệ 16:9. */
  children: React.ReactNode;
  scenes: readonly PlayerScene[];
  /** Giây đang xem. */
  time: number;
  playing: boolean;
  /** Chưa mở được thì khóa các nút. */
  ready: boolean;
  onToggle: () => void;
  onSeek: (seconds: number) => void;
  /** Hình nhỏ của cảnh, hiện khi trỏ vào thanh thời gian. */
  renderThumbnail?: (sceneIndex: number) => React.ReactNode;
}

// Khung điều khiển cao 4.5rem. Từ cỡ lg, cả khối lấp vừa chỗ trống mà không vượt chiều rộng cột.
const AREA = "flex items-center justify-center lg:min-h-56 lg:flex-1 lg:[container-type:size]";
const SHELL =
  "group/shell w-full max-w-[max(18rem,calc((100dvh-14rem)*16/9))] rounded-2xl border border-border bg-surface shadow-sm outline-none lg:w-[min(100cqw,calc((100cqh-4.5rem)*16/9))] lg:max-w-none [&:fullscreen]:flex [&:fullscreen]:w-screen [&:fullscreen]:max-w-none [&:fullscreen]:flex-col [&:fullscreen]:rounded-none [&:fullscreen]:border-0";
const PICTURE =
  "cursor-pointer overflow-hidden rounded-t-2xl bg-surface-muted group-[&:fullscreen]/shell:m-auto group-[&:fullscreen]/shell:w-[min(100vw,calc((100vh-4.5rem)*16/9))] group-[&:fullscreen]/shell:rounded-none";

export function PlayerShell({
  children,
  scenes,
  time,
  playing,
  ready,
  onToggle,
  onSeek,
  renderThumbnail,
}: PlayerShellProps): React.JSX.Element {
  const shellRef = useRef<HTMLDivElement | null>(null);
  const { fullscreen, canFullscreen, toggleFullscreen } = useFullscreen(shellRef);
  const duration = scenes.at(-1)?.end ?? 0;
  const usable = ready && duration > 0;
  const title = scenes[sceneIndexAt(scenes, time)]?.title;

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (!usable || event.ctrlKey || event.metaKey || event.altKey) return;
    const onButton = (event.target as HTMLElement).tagName === "BUTTON";
    // Phím cách trên nút thì để trình duyệt tự bấm nút đó, tránh phát rồi dừng ngay.
    if ((event.key === " " && !onButton) || event.key.toLowerCase() === "k") {
      event.preventDefault();
      onToggle();
      return;
    }
    const target = timeForKey(event.key, event.shiftKey, time, duration);
    if (target === null) return;
    event.preventDefault();
    onSeek(target);
  };

  return (
    <div className={AREA}>
      <div ref={shellRef} tabIndex={-1} onKeyDown={handleKeyDown} className={SHELL}>
        {/* Bấm vào hình cũng phát hoặc dừng; người dùng bàn phím có nút bên dưới. */}
        <div className={PICTURE} onClick={() => usable && onToggle()}>
          {children}
        </div>
        <div className="flex h-[4.5rem] flex-col px-3 pb-2 sm:px-4">
          <SceneTrack
            scenes={scenes}
            time={time}
            duration={duration}
            disabled={!usable}
            onSeek={onSeek}
            renderThumbnail={renderThumbnail}
          />
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <button
              type="button"
              aria-label={playing ? "Tạm dừng" : "Phát"}
              title={playing ? "Tạm dừng" : "Phát"}
              disabled={!usable}
              onClick={onToggle}
              className="flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-full bg-fg text-surface transition-opacity hover:opacity-85 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-text focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <svg className="h-4 w-4" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
                {playing ? (
                  <path d="M3.5 2.5h3v11h-3zM9.5 2.5h3v11h-3z" />
                ) : (
                  <path d="M4.5 2.3v11.4a.7.7 0 0 0 1.06.6l9-5.7a.7.7 0 0 0 0-1.2l-9-5.7a.7.7 0 0 0-1.06.6Z" />
                )}
              </svg>
            </button>
            <span className="shrink-0 text-sm tabular-nums text-fg">
              {formatTime(time)}
              <span className="text-fg-muted"> / {formatTime(duration)}</span>
            </span>
            <span className="min-w-0 flex-1 truncate text-sm text-fg-secondary">{title}</span>
            {canFullscreen && (
              <button
                type="button"
                aria-label={fullscreen ? "Thoát toàn màn hình" : "Toàn màn hình"}
                title={fullscreen ? "Thoát toàn màn hình" : "Toàn màn hình"}
                onClick={toggleFullscreen}
                className="flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-lg text-fg-secondary hover:bg-surface-muted hover:text-fg focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-text"
              >
                <svg className="h-4 w-4" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                  <path
                    d={
                      fullscreen
                        ? "M6 2v4H2M10 2v4h4M6 14v-4H2M10 14v-4h4"
                        : "M2 6V2h4M14 6V2h-4M2 10v4h4M14 10v4h-4"
                    }
                    stroke="currentColor"
                    strokeWidth="1.6"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

/** Thanh thời gian: mỗi cảnh một đoạn dài theo thời lượng. Trỏ hoặc kéo thì hiện cảnh ở chỗ đó. */
function SceneTrack({
  scenes,
  time,
  duration,
  disabled,
  onSeek,
  renderThumbnail,
}: {
  scenes: readonly PlayerScene[];
  time: number;
  duration: number;
  disabled: boolean;
  onSeek: (seconds: number) => void;
  renderThumbnail?: (sceneIndex: number) => React.ReactNode;
}) {
  const [pointed, setPointed] = useState<number | null>(null);
  const [dragging, setDragging] = useState(false);
  const percent = (seconds: number) => (duration > 0 ? (seconds / duration) * 100 : 0);
  const pointedIndex = pointed === null ? -1 : sceneIndexAt(scenes, pointed);
  const pointedScene = scenes[pointedIndex];
  const title = scenes[sceneIndexAt(scenes, time)]?.title;

  const timeAt = (event: React.PointerEvent<HTMLDivElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    return Math.min(1, Math.max(0, (event.clientX - box.left) / box.width)) * duration;
  };
  const endDrag = (event: React.PointerEvent<HTMLDivElement>) => {
    setDragging(false);
    // Màn hình cảm ứng không có trạng thái trỏ, nhấc tay là ẩn hình nhỏ.
    if (event.pointerType !== "mouse") setPointed(null);
  };

  return (
    <div
      className={`group/track relative h-6 shrink-0 touch-none ${
        disabled ? "opacity-50" : "cursor-pointer"
      }`}
      onPointerDown={(event) => {
        if (disabled || event.button !== 0) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        setDragging(true);
        setPointed(timeAt(event));
        onSeek(timeAt(event));
      }}
      onPointerMove={(event) => {
        if (disabled) return;
        setPointed(timeAt(event));
        if (dragging) onSeek(timeAt(event));
      }}
      onPointerUp={endDrag}
      onPointerCancel={endDrag}
      onPointerLeave={() => !dragging && setPointed(null)}
    >
      {/* Ô trượt thật để dùng bằng bàn phím và trình đọc màn hình; chuột bấm vào các đoạn bên dưới. */}
      <input
        type="range"
        min={0}
        max={duration}
        step="any"
        value={Math.min(time, duration)}
        disabled={disabled}
        onChange={(event) => onSeek(Number(event.target.value))}
        aria-label="Thanh tua video"
        aria-valuetext={`${formatTime(time)} trên ${formatTime(duration)}${title ? `, ${title}` : ""}`}
        className="peer pointer-events-none absolute inset-0 w-full opacity-0"
      />
      {scenes.map((scene, index) => (
        <span
          key={index}
          aria-hidden="true"
          className={`absolute top-1/2 -translate-y-1/2 overflow-hidden rounded-full bg-border-strong/40 transition-[height] duration-150 ${
            index === pointedIndex ? "h-2.5" : "h-1.5"
          }`}
          style={{
            left: `${percent(scene.start)}%`,
            // Chừa khe giữa hai cảnh, trừ cảnh cuối.
            width: `calc(${percent(scene.end - scene.start)}% - ${index === scenes.length - 1 ? 0 : 3}px)`,
          }}
        >
          <span
            className="block h-full bg-brand-text"
            style={{ width: `${playedShare(scene, time) * 100}%` }}
          />
        </span>
      ))}
      <span
        aria-hidden="true"
        className={`absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface bg-brand-text shadow transition-transform peer-focus-visible:ring-2 peer-focus-visible:ring-brand-text ${
          dragging ? "scale-125" : "group-hover/track:scale-110"
        }`}
        style={{ left: `${percent(Math.min(time, duration))}%` }}
      />
      {pointedScene && pointed !== null && (
        <div
          aria-hidden="true"
          className="pointer-events-none absolute bottom-full z-30 w-44 -translate-x-1/2 rounded-xl border border-border bg-surface p-1.5 text-center shadow-elevated"
          style={{ left: `clamp(5.5rem, ${percent(pointed)}%, 100% - 5.5rem)` }}
        >
          {renderThumbnail?.(pointedIndex)}
          <span className="mt-1 block truncate text-xs font-medium text-fg">
            {pointedScene.title}
          </span>
          <span className="block text-xs tabular-nums text-fg-muted">{formatTime(pointed)}</span>
        </div>
      )}
    </div>
  );
}

/** Phóng cả khung, để nút phát và thanh thời gian vẫn dùng được khi toàn màn hình. */
function useFullscreen(ref: React.RefObject<HTMLDivElement | null>) {
  const [fullscreen, setFullscreen] = useState(false);
  const [canFullscreen, setCanFullscreen] = useState(false);

  useEffect(() => {
    // Safari trên iPhone không cho phóng một khung bất kỳ, khi đó ẩn nút.
    setCanFullscreen(document.fullscreenEnabled === true);
    const update = () =>
      setFullscreen(ref.current !== null && document.fullscreenElement === ref.current);
    document.addEventListener("fullscreenchange", update);
    return () => document.removeEventListener("fullscreenchange", update);
  }, [ref]);

  const toggleFullscreen = () => {
    const change = fullscreen ? document.exitFullscreen() : ref.current?.requestFullscreen();
    change?.catch(() => {});
  };

  return { fullscreen, canFullscreen, toggleFullscreen };
}
