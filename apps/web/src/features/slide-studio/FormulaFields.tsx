"use client";

/** Ô nhập LaTeX và hàng nút ký hiệu, dùng chung cho khung nổi và khay dưới đáy. */
import React, { useId, useLayoutEffect, useRef } from "react";
import { getLatexBraceWarning } from "@/lib/formula";
import { FieldLabel, Textarea } from "@/ui";
import { FORMULA_SYMBOLS, insertSymbol, type FormulaSymbol } from "./formula-symbols";

export interface FormulaFieldsProps {
  label: string;
  value: string;
  inputRef: React.RefObject<HTMLTextAreaElement | null>;
  /** Hiện nhãn phía trên ô nhập (ẩn khi khay đã có tiêu đề riêng). */
  showLabel?: boolean;
  /** Cỡ chạm tối thiểu 44px và chữ 16px cho khay trên màn hình hẹp. */
  touch?: boolean;
  onChange: (text: string) => void;
  onKeyDown?: (event: React.KeyboardEvent<HTMLTextAreaElement>) => void;
}

export function FormulaFields({
  label,
  value,
  inputRef,
  showLabel = true,
  touch = false,
  onChange,
  onKeyDown,
}: FormulaFieldsProps): React.JSX.Element {
  const inputId = useId();
  const warningId = `${inputId}-warning`;
  const pendingCaretRef = useRef<number | null>(null);
  const warning = getLatexBraceWarning(value);

  useLayoutEffect(() => {
    if (pendingCaretRef.current === null || !inputRef.current) return;
    const caret = pendingCaretRef.current;
    pendingCaretRef.current = null;
    inputRef.current.focus();
    inputRef.current.setSelectionRange(caret, caret);
  }, [value, inputRef]);

  const applySymbol = (symbol: FormulaSymbol) => {
    const input = inputRef.current;
    const start = input?.selectionStart ?? value.length;
    const end = input?.selectionEnd ?? value.length;
    const next = insertSymbol(value, start, end, symbol);
    pendingCaretRef.current = next.caret;
    onChange(next.text);
  };

  return (
    <>
      {showLabel && <FieldLabel htmlFor={inputId}>{label} (LaTeX)</FieldLabel>}
      <div className={touch ? "mb-2 grid grid-cols-5 gap-1.5" : "mb-2 grid grid-cols-10 gap-1"}>
        {FORMULA_SYMBOLS.map((symbol) => (
          <button
            key={symbol.name}
            type="button"
            aria-label={symbol.name}
            title={symbol.name}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => applySymbol(symbol)}
            className={`flex cursor-pointer items-center justify-center rounded-md border border-border bg-surface-muted font-mono text-fg hover:bg-surface focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-text ${
              touch ? "min-h-11 min-w-11 text-sm" : "h-8 text-xs"
            }`}
          >
            {symbol.label}
          </button>
        ))}
      </div>
      <Textarea
        id={inputId}
        ref={inputRef}
        rows={2}
        className={touch ? "font-mono text-base!" : "font-mono text-xs"}
        spellCheck={false}
        value={value}
        aria-label={showLabel ? undefined : `${label} (LaTeX)`}
        aria-invalid={Boolean(warning)}
        aria-describedby={warning ? warningId : undefined}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={onKeyDown}
      />
      {warning && (
        <p id={warningId} role="status" className="mt-1.5 text-xs text-warning">
          {warning}
        </p>
      )}
    </>
  );
}
