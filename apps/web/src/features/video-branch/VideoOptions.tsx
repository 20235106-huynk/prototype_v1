"use client";

/** Giọng đọc và tùy chọn video, hỏi lúc làm video. */
import React from "react";
import type {
  AnimationStyle,
  VideoCustomization,
  VideoResolution,
} from "@lecture/design-system";
import { CheckboxField, FieldLabel, Select } from "@/ui";

export function VideoOptions({
  options,
  onChange,
}: {
  options: VideoCustomization;
  onChange: (options: VideoCustomization) => void;
}) {
  const set = (patch: Partial<VideoCustomization>) => onChange({ ...options, ...patch });

  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
      <div>
        <FieldLabel htmlFor="voice">Giọng đọc</FieldLabel>
        <Select id="voice" value={options.voice} onChange={(e) => set({ voice: e.target.value })}>
          <option value="vi-female-1">Nữ miền Bắc</option>
          <option value="vi-male-1">Nam trầm</option>
          <option value="vi-female-2">Nữ miền Nam</option>
          <option value="en-female-1">Tiếng Anh (Nữ)</option>
        </Select>
      </div>
      <div>
        <FieldLabel htmlFor="speech-rate">
          Tốc độ đọc: {options.speech_rate.toFixed(2)} lần
        </FieldLabel>
        <input
          id="speech-rate"
          type="range"
          min={0.8}
          max={1.3}
          step={0.05}
          value={options.speech_rate}
          onChange={(e) => set({ speech_rate: Number(e.target.value) })}
          className="w-full accent-brand-text"
        />
      </div>
      <div>
        <FieldLabel htmlFor="resolution">Độ nét</FieldLabel>
        <Select
          id="resolution"
          value={options.resolution}
          onChange={(e) => set({ resolution: e.target.value as VideoResolution })}
        >
          <option value="1080p">Nét cao (1080p)</option>
          <option value="720p">Vừa (720p), làm nhanh hơn</option>
        </Select>
      </div>
      <div>
        <FieldLabel htmlFor="animation">Hiệu ứng chuyển cảnh</FieldLabel>
        <Select
          id="animation"
          value={options.animation_style}
          onChange={(e) => set({ animation_style: e.target.value as AnimationStyle })}
        >
          <option value="smooth">Chuyển động mượt</option>
          <option value="minimal">Hiện mờ nhẹ</option>
          <option value="none">Không hiệu ứng</option>
        </Select>
      </div>
      <CheckboxField
        checked={options.include_subtitles}
        onChange={(include_subtitles) => set({ include_subtitles })}
        label="Hiện phụ đề trên video"
      />
    </div>
  );
}
