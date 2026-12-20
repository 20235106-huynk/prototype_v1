import React from "react";

export function FieldLabel({
  children,
  hint,
  htmlFor,
  className = "",
}: {
  children: React.ReactNode;
  hint?: string;
  htmlFor?: string;
  className?: string;
}) {
  return (
    <div className={`mb-1.5 flex items-baseline justify-between gap-2 ${className}`}>
      <label htmlFor={htmlFor} className="block text-xs font-medium text-fg-secondary">
        {children}
      </label>
      {hint && <span className="text-[11px] text-fg-muted">{hint}</span>}
    </div>
  );
}

const BASE_CONTROL =
  "w-full rounded-xl border border-border bg-canvas-subtle px-3 py-2 text-sm text-fg placeholder:text-fg-muted transition-colors hover:border-border-strong focus:border-brand focus:outline-none";

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className = "", ...props }, ref) => (
  <input ref={ref} className={`${BASE_CONTROL} ${className}`} {...props} />
));
Input.displayName = "Input";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className = "", ...props }, ref) => (
  <textarea ref={ref} className={`${BASE_CONTROL} ${className}`} {...props} />
));
Textarea.displayName = "Textarea";

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className = "", children, ...props }, ref) => (
  <select ref={ref} className={`${BASE_CONTROL} cursor-pointer ${className}`} {...props}>
    {children}
  </select>
));
Select.displayName = "Select";

export function CheckboxField({
  checked,
  onChange,
  label,
  description,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: React.ReactNode;
  description?: string;
}) {
  return (
    <label className="inline-flex cursor-pointer items-start gap-2.5 select-none">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 h-4 w-4 rounded border-border accent-[var(--ds-brand)]"
      />
      <span className="text-sm leading-tight text-fg">
        {label}
        {description && (
          <span className="mt-0.5 block text-xs text-fg-muted">{description}</span>
        )}
      </span>
    </label>
  );
}
