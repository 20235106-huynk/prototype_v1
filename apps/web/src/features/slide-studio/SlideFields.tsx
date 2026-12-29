"use client";

/**
 * Mục Chung ở cột phải: mức nhận thức, màu của cả bộ slide và chữ bị ẩn theo bố cục.
 * Chữ trên slide được sửa ngay tại chỗ (SlideTextEditing).
 */
import React from "react";
import {
  BLOOM_LEVEL_META,
  SLIDE_THEME_LIST,
  type BloomLevel,
  type SlideSpec,
  type SlideThemeName,
} from "@lecture/design-system";
import { FieldLabel, Input, Select, Textarea } from "@/ui";
import { getHiddenTextGroups } from "./inspector";

export function SlideFields({
  slide,
  themeName,
  themeDisabled = false,
  onChange,
  onThemeChange,
}: {
  slide: SlideSpec;
  themeName: SlideThemeName;
  themeDisabled?: boolean;
  onChange: (patch: Partial<SlideSpec>) => void;
  onThemeChange: (theme: SlideThemeName) => void;
}): React.JSX.Element {
  const hidden = getHiddenTextGroups(slide);

  return (
    <>
      <div>
        <FieldLabel htmlFor="slide-bloom">Mức nhận thức</FieldLabel>
        <Select
          id="slide-bloom"
          value={slide.bloom_level || "understand"}
          onChange={(e) => onChange({ bloom_level: e.target.value as BloomLevel })}
        >
          {Object.entries(BLOOM_LEVEL_META).map(([key, meta]) => (
            <option key={key} value={key}>
              {meta.label}
            </option>
          ))}
        </Select>
      </div>

      <div>
        <FieldLabel htmlFor="slide-deck-theme">Màu của cả bộ slide</FieldLabel>
        <Select
          id="slide-deck-theme"
          disabled={themeDisabled}
          value={themeName}
          onChange={(e) => onThemeChange(e.target.value as SlideThemeName)}
        >
          {SLIDE_THEME_LIST.map((theme) => (
            <option key={theme.name} value={theme.name}>
              {theme.label}
            </option>
          ))}
        </Select>
      </div>

      {hidden.length > 0 && (
        <div className="space-y-3 rounded-xl border border-border bg-canvas-subtle p-3">
          <p className="text-xs text-warning">Bố cục này không hiện hết phần chữ dưới đây.</p>
          {hidden.includes("bullets") && (
            <div>
              <FieldLabel htmlFor="slide-hidden-bullets">Các ý (mỗi dòng 1 ý)</FieldLabel>
              <Textarea
                id="slide-hidden-bullets"
                rows={4}
                value={slide.bullets.join("\n")}
                onChange={(e) => onChange({ bullets: e.target.value.split("\n") })}
              />
            </div>
          )}
          {hidden.includes("formula") && (
            <div>
              <FieldLabel htmlFor="slide-hidden-formula">Công thức (LaTeX)</FieldLabel>
              <Input
                id="slide-hidden-formula"
                className="font-mono text-xs"
                value={slide.formula_latex || ""}
                onChange={(e) => onChange({ formula_latex: e.target.value || null })}
              />
            </div>
          )}
          {hidden.includes("code") && (
            <div>
              <FieldLabel htmlFor="slide-hidden-code">Đoạn mã</FieldLabel>
              <Textarea
                id="slide-hidden-code"
                rows={3}
                className="font-mono text-xs"
                value={slide.code_block || ""}
                onChange={(e) => onChange({ code_block: e.target.value || null })}
              />
            </div>
          )}
        </div>
      )}
    </>
  );
}
