"use client";

/** Khung sửa các khối chuyên môn trên slide, dựng từ bảng mô tả ELEMENT_FORMS. */
import React, { useEffect, useId, useRef, useState } from "react";
import {
  SLIDE_ELEMENT_META,
  type FlowDiagramElement,
  type MiniQuizElement,
  type SlideElement,
  type SlideElementGroup,
  type SlideElementType,
  type SlideLayout,
} from "@lecture/design-system";
import { Button, CheckboxField, FieldLabel, Select } from "@/ui";
import {
  addItem,
  ELEMENT_FORMS,
  elementProblems,
  formatHighlightLines,
  HIDDEN_ELEMENT_LAYOUTS,
  itemTitle,
  MAX_SLIDE_ELEMENTS,
  newElement,
  parseHighlightLines,
  removeItem,
  setField,
  type ElementField,
  type ElementList,
} from "./element-form";
import {
  FieldError,
  SelectField,
  TextareaField,
  TextField,
} from "./figure-fields/FieldControl";

const GROUP_ORDER: readonly SlideElementGroup[] = [
  "stem_math_physics",
  "computer_science",
  "humanities_business",
  "languages",
  "general",
];

const GROUP_LABELS: Record<SlideElementGroup, string> = {
  stem_math_physics: "Toán – Lý – Hóa – Kỹ thuật",
  computer_science: "CNTT & Lập trình",
  humanities_business: "Kinh tế – Xã hội – Ngữ văn – Lịch sử",
  languages: "Ngoại ngữ",
  general: "Sư phạm dùng chung",
};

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

function HighlightLinesField({
  label,
  placeholder,
  lines,
  error,
  onChange,
}: {
  label: string;
  placeholder?: string;
  lines: readonly number[];
  error?: string;
  onChange: (next: number[]) => void;
}) {
  const [text, setText] = useState(() => formatHighlightLines(lines));
  const [parseError, setParseError] = useState<string | undefined>(undefined);

  const formatted = formatHighlightLines(lines);
  const prevFormattedRef = useRef(formatted);
  useEffect(() => {
    if (prevFormattedRef.current === formatted) return;
    prevFormattedRef.current = formatted;
    setText(formatted);
    setParseError(undefined);
  }, [formatted]);

  return (
    <TextField
      label={label}
      hint="Ví dụ: 2, 4-6"
      placeholder={placeholder}
      value={text}
      error={parseError ?? error}
      onChange={(nextText) => {
        setText(nextText);
        const parsed = parseHighlightLines(nextText);
        if (parsed.error) {
          setParseError(parsed.error);
          return;
        }
        setParseError(undefined);
        prevFormattedRef.current = formatHighlightLines(parsed.lines);
        onChange(parsed.lines);
      }}
    />
  );
}

function ElementFieldControl({
  element,
  field,
  label,
  value,
  error,
  onChange,
}: {
  element: SlideElement;
  field: ElementField;
  label: string;
  value: unknown;
  error?: string;
  onChange: (value: unknown) => void;
}) {
  const hint =
    !field.required && !field.allowEmpty && field.kind !== "choice"
      ? "Không bắt buộc"
      : undefined;

  if (field.kind === "toggle") {
    return (
      <CheckboxField
        checked={Boolean(value)}
        label={label}
        onChange={(checked) => onChange(checked)}
      />
    );
  }

  if (field.kind === "numbers") {
    const lines = Array.isArray(value) ? (value as number[]) : [];
    return (
      <HighlightLinesField
        label={label}
        placeholder={field.placeholder}
        lines={lines}
        error={error}
        onChange={(next) => onChange(next)}
      />
    );
  }

  if (field.kind === "index") {
    const options = ((element as MiniQuizElement).options ?? []).map((_, idx) => ({
      value: String(idx),
      label: `Đáp án ${String.fromCharCode(65 + idx)}`,
    }));
    const current = typeof value === "number" ? String(value) : "0";
    return (
      <SelectField
        label={label}
        value={current}
        options={options}
        error={error}
        onChange={(val) => onChange(Number(val))}
      />
    );
  }

  if (field.kind === "node") {
    const nodes = (element as FlowDiagramElement).nodes ?? [];
    const options = nodes.map((n) => ({
      value: n.id,
      label: n.label || n.id,
    }));
    const current = typeof value === "string" ? value : "";
    return (
      <SelectField
        label={label}
        value={current}
        options={options}
        error={error}
        onChange={(val) => onChange(val)}
      />
    );
  }

  if (field.kind === "choice") {
    const current = typeof value === "string" ? value : "";
    return (
      <SelectField
        label={label}
        value={current}
        options={field.options ?? []}
        error={error}
        onChange={(val) => onChange(val)}
      />
    );
  }

  const strVal = typeof value === "string" ? value : "";
  if (field.kind === "code") {
    return (
      <TextareaField
        label={label}
        hint={hint}
        rows={3}
        mono
        value={strVal}
        placeholder={field.placeholder}
        error={error}
        onChange={(val) => onChange(val)}
      />
    );
  }

  if (field.kind === "long") {
    return (
      <TextareaField
        label={label}
        hint={hint}
        rows={2}
        value={strVal}
        placeholder={field.placeholder}
        error={error}
        onChange={(val) => onChange(val)}
      />
    );
  }

  return (
    <TextField
      label={label}
      hint={hint}
      value={strVal}
      placeholder={field.placeholder}
      error={error}
      onChange={(val) => onChange(val)}
    />
  );
}

function ElementListSection({
  element,
  list,
  errors,
  onChange,
}: {
  element: SlideElement;
  list: ElementList;
  errors: ReadonlyMap<string, string>;
  onChange: (next: SlideElement) => void;
}) {
  const errorId = useId();
  const record = element as unknown as Record<string, unknown>;
  const items = Array.isArray(record[list.path]) ? (record[list.path] as unknown[]) : [];
  const isStringList = list.fields.length === 1 && list.fields[0].path === "";
  const canAdd = items.length < list.max;
  const canRemove = items.length > list.min;
  const listError = errors.get(list.path);

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-medium text-fg-secondary">
          {list.label} ({items.length}/{list.max})
        </span>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={!canAdd}
          onClick={() => onChange(addItem(element, list.path))}
        >
          Thêm {list.itemLabel.toLowerCase()}
        </Button>
      </div>
      <FieldError id={errorId} error={listError} />

      <div className="space-y-2">
        {items.map((item, idx) => {
          const title = itemTitle(list, idx);
          if (isStringList) {
            const field = list.fields[0];
            const path = `${list.path}.${idx}`;
            return (
              <div key={idx} className="flex items-start gap-2">
                <div className="min-w-0 flex-1">
                  <ElementFieldControl
                    element={element}
                    field={field}
                    label={title}
                    value={item}
                    error={errors.get(path)}
                    onChange={(val) => onChange(setField(element, path, val))}
                  />
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="mt-6 shrink-0"
                  disabled={!canRemove}
                  aria-label={`Xóa ${title}`}
                  onClick={() => onChange(removeItem(element, list.path, idx))}
                >
                  Xóa
                </Button>
              </div>
            );
          }

          const obj = (item && typeof item === "object" ? item : {}) as Record<string, unknown>;
          const itemKey =
            element.type === "flow_diagram" && list.path === "nodes" && typeof obj.id === "string"
              ? obj.id
              : idx;

          return (
            <div
              key={itemKey}
              className="space-y-2 rounded-lg border border-border/70 bg-canvas-subtle/40 p-2.5"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-fg-secondary">{title}</span>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={!canRemove}
                  aria-label={`Xóa ${title}`}
                  onClick={() => onChange(removeItem(element, list.path, idx))}
                >
                  Xóa
                </Button>
              </div>
              {list.fields.map((field) => {
                const path = `${list.path}.${idx}.${field.path}`;
                return (
                  <ElementFieldControl
                    key={field.path}
                    element={element}
                    field={field}
                    label={field.label}
                    value={obj[field.path]}
                    error={errors.get(path)}
                    onChange={(val) => onChange(setField(element, path, val))}
                  />
                );
              })}
            </div>
          );
        })}
      </div>
    </div>
  );
}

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
