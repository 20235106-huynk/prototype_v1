"use client";

/** Các ô sửa chữ của một slide. */
import React from "react";
import {
  BLOOM_LEVEL_META,
  SLIDE_LAYOUT_META,
  type BloomLevel,
  type SlideLayout,
  type SlideSpec,
} from "@lecture/design-system";
import { getLatexBraceWarning } from "@/lib/formula";
import { FieldLabel, Input, Select, Textarea } from "@/ui";
import { ElementsEditor } from "./ElementsEditor";
import { getContentFieldGroups, type ContentFieldGroup } from "./inspector";

/** Ô nhiều dòng, mỗi dòng là một ý. Dòng trống được bỏ lúc lưu. */
function LinesField({
  label,
  lines,
  onChange,
}: {
  label: string;
  lines: string[];
  onChange: (lines: string[]) => void;
}) {
  return (
    <div>
      <FieldLabel>{label}</FieldLabel>
      <Textarea
        rows={4}
        value={lines.join("\n")}
        onChange={(e) => onChange(e.target.value.split("\n"))}
      />
    </div>
  );
}

export function SlideFields({
  slide,
  onChange,
  visibleGroups,
  showElements = true,
}: {
  slide: SlideSpec;
  onChange: (patch: Partial<SlideSpec>) => void;
  visibleGroups?: readonly ContentFieldGroup[];
  showElements?: boolean;
}): React.JSX.Element {
  const formulaBraceWarning = getLatexBraceWarning(slide.formula_latex);
  const groups = new Set(visibleGroups ?? getContentFieldGroups(slide));

  return (
    <>
      {groups.has("basics") && (
        <>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <FieldLabel>Kiểu bố cục</FieldLabel>
              <Select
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
              <FieldLabel>Mức nhận thức</FieldLabel>
              <Select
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

          <div>
            <FieldLabel>Tiêu đề</FieldLabel>
            <Input value={slide.title} onChange={(e) => onChange({ title: e.target.value })} />
          </div>
          <div>
            <FieldLabel hint="Không bắt buộc">Dòng mô tả phụ</FieldLabel>
            <Input
              value={slide.subtitle || ""}
              onChange={(e) => onChange({ subtitle: e.target.value || null })}
            />
          </div>
        </>
      )}

      {groups.has("columns") && (
        <div className="grid grid-cols-2 gap-3">
          <LinesField
            label="Cột trái (mỗi dòng 1 ý)"
            lines={slide.left_column ?? []}
            onChange={(left_column) => onChange({ left_column })}
          />
          <LinesField
            label="Cột phải (mỗi dòng 1 ý)"
            lines={slide.right_column ?? []}
            onChange={(right_column) => onChange({ right_column })}
          />
        </div>
      )}

      {groups.has("bullets") && (
        <LinesField
          label="Các ý trên slide (mỗi dòng 1 ý)"
          lines={slide.bullets ?? []}
          onChange={(bullets) => onChange({ bullets })}
        />
      )}

      {groups.has("formula") && (
        <div>
          <FieldLabel htmlFor="slide-formula-latex" hint="Viết theo kiểu LaTeX">
            Công thức toán
          </FieldLabel>
          <Input
            id="slide-formula-latex"
            className={`font-mono text-xs ${
              formulaBraceWarning ? "border-warning focus:border-warning" : ""
            }`}
            aria-invalid={Boolean(formulaBraceWarning)}
            aria-describedby={formulaBraceWarning ? "slide-formula-warning" : undefined}
            value={slide.formula_latex || ""}
            onChange={(e) => onChange({ formula_latex: e.target.value || null })}
          />
          {formulaBraceWarning && (
            <p
              id="slide-formula-warning"
              role="status"
              className="mt-1.5 text-xs text-warning"
            >
              {formulaBraceWarning}
            </p>
          )}
        </div>
      )}

      {groups.has("code") && (
        <div>
          <FieldLabel hint={slide.code_language || undefined}>Đoạn mã minh họa</FieldLabel>
          <Textarea
            rows={3}
            className="font-mono text-xs"
            value={slide.code_block || ""}
            onChange={(e) => onChange({ code_block: e.target.value || null })}
          />
        </div>
      )}

      {showElements && (
        <ElementsEditor
          layout={slide.layout}
          elements={slide.elements ?? []}
          onChange={(elements) => onChange({ elements })}
        />
      )}

      {groups.has("callout") && (
        <div>
          <FieldLabel hint="Hiện cuối slide">Dòng ghi nhớ đóng khung</FieldLabel>
          <Input
            value={slide.callout || ""}
            onChange={(e) => onChange({ callout: e.target.value || null })}
          />
        </div>
      )}

      {groups.has("notes") && (
        <div>
          <FieldLabel hint="Chỉ bạn thấy lúc đứng lớp">Ghi chú cho người dạy</FieldLabel>
          <Textarea
            rows={3}
            value={slide.speaker_notes ?? ""}
            onChange={(e) => onChange({ speaker_notes: e.target.value })}
          />
        </div>
      )}
    </>
  );
}
