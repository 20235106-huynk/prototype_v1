import React from "react";

type ButtonVariant = "primary" | "strong" | "secondary" | "outline" | "ghost" | "success" | "danger";
type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-brand text-fg-on-brand hover:bg-brand-hover shadow-sm font-semibold",
  // Nút nổi bật trong một khung nhỏ, khi nút vàng đã dành cho việc chính của cả màn hình.
  strong:
    "bg-fg text-surface font-semibold hover:opacity-90",
  secondary:
    "bg-surface text-fg border border-border font-medium hover:bg-surface-muted",
  outline:
    "bg-transparent text-brand-text border border-brand-text/50 hover:bg-brand-subtle",
  ghost:
    "bg-transparent text-fg-secondary font-medium hover:bg-surface-muted hover:text-fg",
  success:
    "bg-success text-canvas hover:opacity-90 font-semibold shadow-sm",
  danger:
    "bg-danger-subtle text-danger border border-danger/40 hover:bg-danger/20",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "px-3 py-1.5 text-xs rounded-lg gap-1.5",
  md: "px-4 py-2 text-sm rounded-lg gap-2",
  lg: "px-6 py-2.5 text-sm rounded-lg gap-2.5",
};

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      variant = "primary",
      size = "md",
      loading = false,
      disabled,
      className = "",
      children,
      ...props
    },
    ref
  ) => {
    return (
      <button
        ref={ref}
        disabled={disabled || loading}
        aria-busy={loading}
        className={`inline-flex cursor-pointer items-center justify-center transition-all duration-150 disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
        {...props}
      >
        {loading && (
          <span
            className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent"
            aria-hidden="true"
          />
        )}
        {children}
      </button>
    );
  }
);
Button.displayName = "Button";
