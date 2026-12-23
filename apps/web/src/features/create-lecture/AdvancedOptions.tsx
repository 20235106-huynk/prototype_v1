"use client";

/** "Tùy chỉnh thêm": màu slide, độ chi tiết, ngôn ngữ, số slide. Đóng sẵn. */
import React from "react";
import {
  SLIDE_THEME_LIST,
  type DetailLevel,
  type SlideCustomization,
  type SlideThemeName,
} from "@lecture/design-system";
import { CheckboxField, FieldLabel, Input, Select } from "@/ui";
import type { LessonValues } from "./lesson-values";

export function AdvancedOptions({
  values,
  onChange,
}: {
  values: LessonValues;
  onChange: (values: LessonValues) => void;
}) {
  const slide = values.renderOptions.slide;
  const setSlide = (patch: Partial<SlideCustomization>) =>
    onChange({
      ...values,
      renderOptions: { ...values.renderOptions, slide: { ...slide, ...patch } },
    });

  return (
    <details className="rounded-xl border border-border bg-canvas-subtle p-4">
      <summary className="cursor-pointer text-sm font-medium">Tùy chỉnh thêm</summary>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div>
          <FieldLabel htmlFor="theme">Màu slide</FieldLabel>
          <Select
            id="theme"
            value={slide.theme_name ?? ""}
            onChange={(e) =>
              setSlide({ theme_name: (e.target.value || null) as SlideThemeName | null })
            }
          >
            <option value="">Theo môn học</option>
            {SLIDE_THEME_LIST.map((theme) => (
              <option key={theme.name} value={theme.name}>
                {theme.label}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <FieldLabel htmlFor="detail">Độ chi tiết</FieldLabel>
          <Select
            id="detail"
            value={slide.detail_level}
            onChange={(e) => setSlide({ detail_level: e.target.value as DetailLevel })}
          >
            <option value="concise">Ngắn gọn</option>
            <option value="balanced">Vừa phải</option>
            <option value="detailed">Chi tiết</option>
          </Select>
        </div>
        <div>
          <FieldLabel htmlFor="language">Ngôn ngữ của bài</FieldLabel>
          <Select
            id="language"
            value={values.language}
            onChange={(e) => onChange({ ...values, language: e.target.value })}
          >
            <option value="vi">Tiếng Việt</option>
            <option value="en">Tiếng Anh</option>
          </Select>
        </div>
        <div>
          <FieldLabel htmlFor="slide-count">Số slide</FieldLabel>
          <Input
            id="slide-count"
            type="number"
            min={1}
            max={60}
            placeholder="Tự động theo nội dung"
            value={slide.target_slide_count ?? ""}
            onChange={(e) =>
              setSlide({ target_slide_count: e.target.value ? Number(e.target.value) : null })
            }
          />
        </div>
        <CheckboxField
          checked={slide.show_citations}
          onChange={(show_citations) => setSlide({ show_citations })}
          label="Ghi trang tài liệu ở chân mỗi slide"
        />
      </div>
    </details>
  );
}
