import React from "react";

type AlertVariant = "info" | "success" | "warning" | "danger";

const ALERT_CLASSES: Record<AlertVariant, string> = {
  info: "bg-brand-subtle text-brand-text border-brand-text/30",
  success: "bg-success-subtle text-success border-success/30",
  warning: "bg-warning-subtle text-warning border-warning/30",
  danger: "bg-danger-subtle text-danger border-danger/30",
};

export function Alert({
  variant = "info",
  title,
  children,
  className = "",
}: {
  variant?: AlertVariant;
  title?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={`rounded-xl border px-4 py-3 text-sm ${ALERT_CLASSES[variant]} ${className}`}
    >
      {title && <div className="mb-0.5 font-semibold">{title}</div>}
      <div className="text-xs leading-relaxed opacity-95">{children}</div>
    </div>
  );
}
