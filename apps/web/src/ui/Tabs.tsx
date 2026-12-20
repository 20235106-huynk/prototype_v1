import React from "react";

export interface TabOption<T extends string> {
  id: T;
  label: string;
  badge?: string | number;
  disabled?: boolean;
}

export function Tabs<T extends string>({
  options,
  value,
  onChange,
  className = "",
}: {
  options: TabOption<T>[];
  value: T;
  onChange: (next: T) => void;
  className?: string;
}) {
  return (
    <div
      role="tablist"
      className={`inline-flex flex-wrap gap-1 rounded-xl border border-border bg-canvas-subtle p-1 ${className}`}
    >
      {options.map((opt) => {
        const active = opt.id === value;
        return (
          <button
            key={opt.id}
            type="button"
            role="tab"
            aria-selected={active}
            disabled={opt.disabled}
            onClick={() => onChange(opt.id)}
            className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all disabled:cursor-not-allowed disabled:opacity-40 ${
              active
                ? "bg-surface text-fg shadow-sm border border-border"
                : "text-fg-muted hover:text-fg"
            }`}
          >
            <span>{opt.label}</span>
            {opt.badge !== undefined && (
              <span className="rounded-full bg-brand-subtle px-1.5 py-0.2 text-[10px] font-semibold text-brand-text">
                {opt.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
