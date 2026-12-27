/** Mục lục thời gian: bấm một phần để xem từ đó. */
import React from "react";
import type { VideoChapter } from "@lecture/design-system";
import { formatTime } from "./format-time";

export function ChapterList({
  chapters,
  onSelect,
}: {
  chapters: VideoChapter[];
  onSelect: (seconds: number) => void;
}) {
  if (chapters.length === 0) return null;
  return (
    <nav aria-label="Các phần trong video">
      <h2 className="mb-2 font-semibold">Các phần trong video</h2>
      <ol className="space-y-2">
        {chapters.map((chapter, index) => (
          <li key={index}>
            <button
              type="button"
              onClick={() => onSelect(chapter.start_sec)}
              className="flex min-h-12 w-full cursor-pointer items-center gap-3 rounded-xl border border-border bg-surface-elevated px-4 py-2 text-left"
            >
              <span className="tabular-nums text-fg-muted">{formatTime(chapter.start_sec)}</span>
              <span>{chapter.title}</span>
            </button>
          </li>
        ))}
      </ol>
    </nav>
  );
}
