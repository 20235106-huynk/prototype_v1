"use client";

/**
 * Phần của slide không nằm trên mặt slide: bố cục, mức nhận thức, thêm thành phần, ghi chú.
 * Chữ trên slide được sửa ngay tại chỗ (SlideTextEditing).
 */
import React from "react";
import {
  BLOOM_LEVEL_META,
  SLIDE_LAYOUT_META,
  type BloomLevel,
  type SlideLayout,
  type SlideSpec,
} from "@lecture/design-system";
import { Button, FieldLabel, Input, Select, Textarea } from "@/ui";
import {
  ADDABLE_PART_LABELS,
  getAddableParts,
  getHiddenTextGroups,
  type AddablePart,
} from "./inspector";

export function SlideFields({
  slide,
  onChange,
  onAdd,
}: {
  slide: SlideSpec;
  onChange: (patch: Partial<SlideSpec>) => void;
  onAdd: (part: AddablePart) => void;
}): React.JSX.Element {
  const hidden = getHiddenTextGroups(slide);
  const addable = getAddableParts(slide);

  return (
    <>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <FieldLabel htmlFor="slide-layout">Kiểu bố cục</FieldLabel>
          <Select
            id="slide-layout"
            value={slide.layout}
            onChange={(e) => onChange({ layout: e.target.value as SlideLayout })}
          >
            {Object.entries(SLIDE_LAYOUT_META).map(([key, meta]) => (
              <option key={key} value={key}>
                {meta.label}
              </option>
            ))}
          </Select>
        </div>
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
      </div>

      {addable.length > 0 && (
        <div role="group" aria-labelledby="slide-add-label">
          <p id="slide-add-label" className="mb-1.5 text-xs font-medium text-fg-secondary">
            Thêm vào slide
          </p>
          <div className="flex flex-wrap gap-1.5">
            {addable.map((part) => (
              <Button key={part} type="button" size="sm" variant="secondary" onClick={() => onAdd(part)}>
                {ADDABLE_PART_LABELS[part]}
              </Button>
            ))}
          </div>
        </div>
      )}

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

      <div>
        <FieldLabel htmlFor="slide-speaker-notes">Ghi chú cho người dạy</FieldLabel>
        <Textarea
          id="slide-speaker-notes"
          rows={6}
          value={slide.speaker_notes ?? ""}
          onChange={(e) => onChange({ speaker_notes: e.target.value })}
        />
      </div>
    </>
  );
}
