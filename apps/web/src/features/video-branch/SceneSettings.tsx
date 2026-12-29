"use client";

/** Phần chỉnh riêng cảnh đang chọn trong cột phải: khoảng nghỉ, ẩn/hiện trong video và sửa slide. */
import React, { useEffect, useRef, useState } from "react";
import type { SlideSpec } from "@lecture/design-system";
import { Button, CheckboxField, FieldLabel, Input } from "@/ui";
import { formatPauseInput, parsePauseInput } from "./scene-plan";

export interface SceneSettingsProps {
  slide: Pick<SlideSpec, "slide_id" | "slide_number" | "title" | "pause_after_sec" | "hidden_from_video">;
  disabled: boolean;
  onPauseChange: (slideId: string, pauseAfterSec: number | null) => Promise<void>;
  onVisibilityChange: (slideId: string, hiddenFromVideo: boolean) => Promise<void>;
  onEditSlide: (slideId: string) => void;
}

export function SceneSettings({
  slide,
  disabled,
  onPauseChange,
  onVisibilityChange,
  onEditSlide,
}: SceneSettingsProps): React.JSX.Element {
  const serverPause = slide.pause_after_sec ?? null;
  const [pauseRaw, setPauseRaw] = useState(() => formatPauseInput(serverPause));
  const [pauseError, setPauseError] = useState<string | null>(null);
  const [pendingHidden, setPendingHidden] = useState<{
    slideId: string;
    hidden: boolean;
    seq: number;
  } | null>(null);
  const submittingRef = useRef(false);
  const visibilitySeqRef = useRef(0);
  const currentSlideIdRef = useRef(slide.slide_id);
  currentSlideIdRef.current = slide.slide_id;

  const effectiveHidden =
    pendingHidden && pendingHidden.slideId === slide.slide_id
      ? pendingHidden.hidden
      : Boolean(slide.hidden_from_video);

  useEffect(() => {
    setPauseRaw(formatPauseInput(serverPause));
    setPauseError(null);
  }, [slide.slide_id, serverPause]);

  async function commitPause() {
    if (disabled || submittingRef.current) return;
    const parsed = parsePauseInput(pauseRaw);
    if (!parsed.ok) {
      setPauseError(parsed.error);
      return;
    }
    setPauseError(null);
    if (parsed.value === serverPause) {
      setPauseRaw(formatPauseInput(serverPause));
      return;
    }
    const targetSlideId = slide.slide_id;
    const targetServerPause = serverPause;
    submittingRef.current = true;
    try {
      await onPauseChange(targetSlideId, parsed.value);
    } catch {
      if (currentSlideIdRef.current === targetSlideId) {
        setPauseRaw(formatPauseInput(targetServerPause));
      }
    } finally {
      submittingRef.current = false;
    }
  }

  return (
    <div className="space-y-3 rounded-xl border border-border bg-surface-elevated p-4">
      <div className="space-y-0.5">
        <h3 className="text-sm font-semibold text-fg">Cảnh {slide.slide_number}</h3>
        <p className="truncate text-xs text-fg-muted">{slide.title || "Chưa có tiêu đề"}</p>
      </div>

      <fieldset disabled={disabled} className="space-y-3">
        <div>
          <FieldLabel htmlFor="scene-pause-after" hint="0–5 giây">
            Nghỉ sau khi đọc (giây)
          </FieldLabel>
          <Input
            id="scene-pause-after"
            data-scene-editing="true"
            type="text"
            inputMode="decimal"
            placeholder="0.6"
            value={pauseRaw}
            onChange={(e) => {
              setPauseRaw(e.target.value);
              if (pauseError) setPauseError(null);
            }}
            onBlur={() => void commitPause()}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                void commitPause();
              }
            }}
          />
          {pauseError ? (
            <p className="mt-1 text-xs text-danger">{pauseError}</p>
          ) : (
            <p className="mt-1 text-xs text-fg-muted">Để trống dùng mặc định 0,6 giây.</p>
          )}
        </div>

        <CheckboxField
          checked={!effectiveHidden}
          onChange={(visible) => {
            if (disabled) return;
            const targetSlideId = slide.slide_id;
            const nextHidden = !visible;
            const seq = visibilitySeqRef.current + 1;
            visibilitySeqRef.current = seq;
            setPendingHidden({ slideId: targetSlideId, hidden: nextHidden, seq });
            void onVisibilityChange(targetSlideId, nextHidden)
              .catch(() => {})
              .finally(() => {
                setPendingHidden((prev) =>
                  prev && prev.slideId === targetSlideId && prev.seq === seq ? null : prev
                );
              });
          }}
          label="Hiện trong video"
          description="Tắt để bỏ slide này khỏi video (vẫn giữ khi trình chiếu và tải PowerPoint)."
        />
      </fieldset>

      <div className="pt-1">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={() => onEditSlide(slide.slide_id)}
        >
          Sửa slide này
        </Button>
      </div>
    </div>
  );
}
