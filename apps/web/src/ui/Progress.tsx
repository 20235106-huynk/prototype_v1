import React from "react";

export function Progress({
  value,
  label,
  className = "",
}: {
  value: number;
  label?: string;
  className?: string;
}) {
  const clamped = Math.max(0, Math.min(100, Math.round(value)));
  return (
    <div
      role="progressbar"
      aria-valuenow={clamped}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label || "Progress"}
      className={`h-2.5 w-full overflow-hidden rounded-full bg-surface-muted ${className}`}
    >
      <div
        className="h-full rounded-full bg-gradient-to-r from-brand to-accent transition-all duration-300"
        style={{ width: `${clamped}%` }}
      />
    </div>
  );
}
