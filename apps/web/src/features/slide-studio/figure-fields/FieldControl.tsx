"use client";

/** Thành phần ô nhập dùng chung cho các form sửa hình: nhãn gắn với ô và lỗi ngay dưới ô. */
import React, { useId } from "react";
import { FieldLabel, Input, Select, Textarea } from "@/ui";

export function FieldError({ id, error }: { id: string; error?: string }) {
  if (!error) return null;
  return (
    <p id={id} className="mt-1 text-xs text-danger">
      {error}
    </p>
  );
}

export function TextField({
  label,
  hint,
  value,
  onChange,
  error,
  placeholder,
  decimal = false,
  className = "",
}: {
  label: string;
  hint?: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  placeholder?: string;
  decimal?: boolean;
  className?: string;
}) {
  const id = useId();
  const errorId = `${id}-err`;
  return (
    <div className={className}>
      <FieldLabel htmlFor={id} hint={hint}>
        {label}
      </FieldLabel>
      <Input
        id={id}
        type="text"
        inputMode={decimal ? "decimal" : undefined}
        value={value}
        placeholder={placeholder}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        className={error ? "border-danger focus:border-danger" : ""}
        onChange={(e) => onChange(e.target.value)}
      />
      <FieldError id={errorId} error={error} />
    </div>
  );
}

export function SelectField<T extends string>({
  label,
  value,
  onChange,
  options,
  error,
  className = "",
}: {
  label: string;
  value: T;
  onChange: (value: T) => void;
  options: readonly { value: T; label: string }[];
  error?: string;
  className?: string;
}) {
  const id = useId();
  const errorId = `${id}-err`;
  return (
    <div className={className}>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <Select
        id={id}
        value={value}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        onChange={(e) => onChange(e.target.value as T)}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </Select>
      <FieldError id={errorId} error={error} />
    </div>
  );
}

export function TextareaField({
  label,
  hint,
  value,
  onChange,
  error,
  placeholder,
  rows = 2,
  mono = false,
  className = "",
}: {
  label: string;
  hint?: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  placeholder?: string;
  rows?: number;
  mono?: boolean;
  className?: string;
}) {
  const id = useId();
  const errorId = `${id}-err`;
  return (
    <div className={className}>
      <FieldLabel htmlFor={id} hint={hint}>
        {label}
      </FieldLabel>
      <Textarea
        id={id}
        rows={rows}
        value={value}
        placeholder={placeholder}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        className={`${mono ? "font-mono text-xs" : ""} ${
          error ? "border-danger focus:border-danger" : ""
        }`.trim()}
        onChange={(e) => onChange(e.target.value)}
      />
      <FieldError id={errorId} error={error} />
    </div>
  );
}
