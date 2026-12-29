"use client";

/** Khung sửa các khối chuyên môn trên slide, dựng từ bảng mô tả ELEMENT_FORMS. */
import React, { useId, useState } from "react";
import {
  SLIDE_ELEMENT_META,
  type SlideElement,
  type SlideElementType,
  type SlideLayout,
} from "@lecture/design-system";
import { Button, FieldLabel, Select } from "@/ui";
import {
  ELEMENT_FORMS,
  elementProblems,
  HIDDEN_ELEMENT_LAYOUTS,
  MAX_SLIDE_ELEMENTS,
  newElement,
  setField,
} from "./element-form";
import { ElementFieldControl, ElementListSection } from "./ElementPanel";
import { GROUP_LABELS, GROUP_ORDER } from "./ElementPicker";

const GROUPED_TYPES = GROUP_ORDER.map((group) => ({
  group,
  label: GROUP_LABELS[group],
  items: (
    Object.entries(SLIDE_ELEMENT_META) as [
      SlideElementType,
      (typeof SLIDE_ELEMENT_META)[SlideElementType],
    ][]
  )
    .filter(([, meta]) => meta.group === group)
    .map(([type, meta]) => ({ type, label: meta.label })),
}));

function ElementCard({
  element,
  errors,
  onChange,
  onRemove,
}: {
  element: SlideElement;
  errors: ReadonlyMap<string, string>;
  onChange: (next: SlideElement) => void;
  onRemove: () => void;
}) {
  // Chữ trong khối sửa ngay trên slide; mở rộng khi cần thêm mục hoặc đổi tùy chọn.
  const [open, setOpen] = useState(false);
  const meta = SLIDE_ELEMENT_META[element.type];
  const form = ELEMENT_FORMS[element.type];
  const record = element as unknown as Record<string, unknown>;

  return (
    <fieldset className="space-y-3 rounded-xl border border-border bg-canvas p-3">
      <legend className="px-1 text-xs font-semibold text-fg">{meta.label}</legend>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] text-fg-muted">
          {!open && errors.size > 0 ? (
            <span className="text-danger">Có ô cần sửa</span>
          ) : (
            meta.description
          )}
        </span>
        <div className="flex shrink-0 items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-expanded={open}
            onClick={() => setOpen((prev) => !prev)}
          >
            {open ? "Thu gọn" : "Mở rộng"}
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={onRemove}>
            Xóa khối
          </Button>
        </div>
      </div>

      {open && (
        <div className="space-y-3">
          {form.fields.map((field) => (
            <ElementFieldControl
              key={field.path}
              element={element}
              field={field}
              label={field.label}
              value={record[field.path]}
              error={errors.get(field.path)}
              onChange={(val) => onChange(setField(element, field.path, val))}
            />
          ))}
          {form.lists.map((list) => (
            <ElementListSection
              key={list.path}
              element={element}
              list={list}
              errors={errors}
              onChange={onChange}
            />
          ))}
        </div>
      )}
    </fieldset>
  );
}

export function ElementsEditor({
  layout,
  elements,
  onChange,
}: {
  layout: SlideLayout;
  elements: SlideElement[];
  onChange: (next: SlideElement[]) => void;
}) {
  const addId = useId();
  const atLimit = elements.length >= MAX_SLIDE_ELEMENTS;
  const hiddenByLayout = elements.length > 0 && HIDDEN_ELEMENT_LAYOUTS.has(layout);

  const errorsByIndex = new Map<number, Map<string, string>>();
  for (const problem of elementProblems(elements)) {
    let map = errorsByIndex.get(problem.index);
    if (!map) {
      map = new Map<string, string>();
      errorsByIndex.set(problem.index, map);
    }
    if (!map.has(problem.path)) {
      map.set(problem.path, problem.message);
    }
  }

  return (
    <div className="space-y-3">
      <div>
        <FieldLabel
          htmlFor={addId}
          hint={atLimit ? `Đã đủ ${MAX_SLIDE_ELEMENTS} khối` : `${elements.length}/${MAX_SLIDE_ELEMENTS}`}
        >
          Thêm khối
        </FieldLabel>
        <Select
          id={addId}
          value=""
          disabled={atLimit}
          onChange={(e) => {
            const type = e.target.value as SlideElementType | "";
            if (!type) return;
            onChange([...elements, newElement(type)]);
          }}
        >
          <option value="">Chọn khối để thêm…</option>
          {GROUPED_TYPES.map((group) => (
            <optgroup key={group.group} label={group.label}>
              {group.items.map((item) => (
                <option key={item.type} value={item.type}>
                  {item.label}
                </option>
              ))}
            </optgroup>
          ))}
        </Select>
      </div>

      {hiddenByLayout && (
        <p className="text-xs text-warning">
          Bố cục này không hiện khối. Đổi bố cục để khối hiện lên slide.
        </p>
      )}

      {elements.map((element, idx) => (
        <ElementCard
          key={`${idx}-${element.type}`}
          element={element}
          errors={errorsByIndex.get(idx) ?? new Map<string, string>()}
          onChange={(next) =>
            onChange(elements.map((el, i) => (i === idx ? next : el)))
          }
          onRemove={() => onChange(elements.filter((_, i) => i !== idx))}
        />
      ))}
    </div>
  );
}
