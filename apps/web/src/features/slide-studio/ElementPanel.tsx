"use client";

/** Phần chỉnh của một khối chuyên môn đang chọn trên slide. */
import React, { useEffect, useId, useRef, useState } from "react";
import {
  blockModule,
  isPackElement,
  packAccepts,
  SLIDE_ELEMENT_META,
  type BlockProblem,
  type FlowDiagramElement,
  type MiniQuizElement,
  type PackElement,
  type SlideElement,
} from "@lecture/design-system";
import { Button, CheckboxField } from "@/ui";
import {
  addItem,
  ELEMENT_FORMS,
  elementProblems,
  formatHighlightLines,
  itemTitle,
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

export interface ElementPanelProps {
  elements: readonly SlideElement[];
  index: number;
  onChange: (next: SlideElement) => void;
  onRemove: () => void;
}

export function HighlightLinesField({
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

export function ElementFieldControl({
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

export function ElementListSection({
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

class PackEditorBoundary extends React.Component<
  { resetKey: PackElement; children: React.ReactNode },
  { failed: boolean; resetKey: PackElement }
> {
  constructor(props: { resetKey: PackElement; children: React.ReactNode }) {
    super(props);
    this.state = { failed: false, resetKey: props.resetKey };
  }

  static getDerivedStateFromError() {
    return { failed: true };
  }

  static getDerivedStateFromProps(
    props: { resetKey: PackElement },
    state: { failed: boolean; resetKey: PackElement }
  ) {
    if (props.resetKey !== state.resetKey) {
      return { failed: false, resetKey: props.resetKey };
    }
    return null;
  }

  render() {
    if (this.state.failed) {
      return (
        <p className="text-xs text-fg-muted">
          Trình sửa của khối này gặp lỗi. Bạn vẫn có thể xóa khối hoặc giữ nguyên dữ liệu.
        </p>
      );
    }
    return this.props.children;
  }
}

function PackElementPanel({
  element,
  onChange,
  onRemove,
}: {
  element: PackElement;
  onChange: (next: SlideElement) => void;
  onRemove: () => void;
}) {
  const mod = blockModule(element.type);
  const accepted = mod ? packAccepts(mod, element) : false;
  const Editor = mod && accepted ? mod.Editor : undefined;

  let problems: readonly BlockProblem[] = [];
  if (mod && accepted && mod.problems) {
    try {
      problems = mod.problems(element);
    } catch {
      problems = [];
    }
  }

  const notice = !mod
    ? "Gói môn của khối này chưa được cài. Dữ liệu vẫn được giữ nguyên khi lưu."
    : !accepted
      ? "Dữ liệu của khối này không đúng dạng để sửa."
      : "Khối này chưa có trình sửa riêng.";

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold text-fg">{mod?.label ?? element.type}</span>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="text-danger!"
          onClick={onRemove}
        >
          Xóa khối
        </Button>
      </div>

      {Editor ? (
        <PackEditorBoundary resetKey={element}>
          <Editor value={element} problems={problems} onChange={onChange} />
        </PackEditorBoundary>
      ) : (
        <p className="text-xs text-fg-muted">{notice}</p>
      )}
    </div>
  );
}

export function ElementPanel({
  elements,
  index,
  onChange,
  onRemove,
}: ElementPanelProps): React.JSX.Element | null {
  const element = elements[index];
  if (!element) return null;

  if (isPackElement(element)) {
    return (
      <PackElementPanel
        element={element}
        onChange={onChange}
        onRemove={onRemove}
      />
    );
  }

  const errors = new Map<string, string>();
  for (const problem of elementProblems(elements)) {
    if (problem.index === index && !errors.has(problem.path)) {
      errors.set(problem.path, problem.message);
    }
  }

  const meta = SLIDE_ELEMENT_META[element.type];
  const form = ELEMENT_FORMS[element.type];
  const record = element as unknown as Record<string, unknown>;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold text-fg">{meta.label}</span>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="text-danger!"
          onClick={onRemove}
        >
          Xóa khối
        </Button>
      </div>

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
    </div>
  );
}
