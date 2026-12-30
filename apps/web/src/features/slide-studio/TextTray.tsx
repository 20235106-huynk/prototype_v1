"use client";

/** Khay sửa chữ và công thức ở đáy màn hình cho màn hình hẹp. */
import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { SlideTextKind } from "@lecture/design-system";
import { Button, Textarea } from "@/ui";
import { FormulaFields } from "./FormulaFields";
import { LineTools } from "./LineTools";
import type { TextList } from "./slide-text";
import { keyboardInset, typedLines } from "./text-tray";

export interface TextTrayProps {
  path: string;
  label: string;
  kind: SlideTextKind;
  value: string;
  /** Con trỏ cần đặt khi mở khay hoặc chuyển sang dòng mới. */
  caret: number | "all";
  /** Tăng mỗi khi cần đặt lại focus/con trỏ dù path giữ nguyên. */
  focusKey: number;
  line: TextList | null;
  onDraftChange: (text: string) => void;
  onInput: (text: string) => void;
  onSplit: (lines: string[]) => boolean;
  onJoinUp: (text: string) => boolean;
  onAddLine: () => void;
  onMoveUp: () => void;
  onMoveDown: () => void;
  onRemoveLine: () => void;
  onDone: () => void;
  onViewportChange?: () => void;
}

function isComposingEvent(event: React.SyntheticEvent): boolean {
  const native = event.nativeEvent as KeyboardEvent | InputEvent;
  return Boolean(native.isComposing || ("keyCode" in native && native.keyCode === 229));
}

/** Đo chiều cao bàn phím ảo bằng visualViewport, gỡ listener khi đóng khay. */
function useKeyboardInset(onChange?: () => void): number {
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  const read = () => {
    if (typeof window === "undefined" || !window.visualViewport) return 0;
    const vv = window.visualViewport;
    return keyboardInset({
      layoutHeight: window.innerHeight,
      visualHeight: vv.height,
      visualOffsetTop: vv.offsetTop,
      scale: vv.scale,
    });
  };

  const [inset, setInset] = useState<number>(read);

  useEffect(() => {
    if (typeof window === "undefined" || !window.visualViewport) return;
    const vv = window.visualViewport;
    const update = () => {
      const next = read();
      setInset((prev) => {
        if (prev !== next) onChangeRef.current?.();
        return next;
      });
    };
    update();
    vv.addEventListener("resize", update);
    vv.addEventListener("scroll", update);
    window.addEventListener("resize", update);
    return () => {
      vv.removeEventListener("resize", update);
      vv.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, []);

  return inset;
}

export function TextTray({
  path,
  label,
  kind,
  value,
  caret,
  focusKey,
  line,
  onDraftChange,
  onInput,
  onSplit,
  onJoinUp,
  onAddLine,
  onMoveUp,
  onMoveDown,
  onRemoveLine,
  onDone,
  onViewportChange,
}: TextTrayProps): React.JSX.Element | null {
  const inset = useKeyboardInset(onViewportChange);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const composingRef = useRef(false);
  const [draft, setDraft] = useState(value);
  const [prevPath, setPrevPath] = useState(path);
  const [prevValue, setPrevValue] = useState(value);

  // Đồng bộ ngay khi đổi đoạn chữ hoặc slide đổi từ bên ngoài (không đụng lúc đang ghép dấu).
  if (path !== prevPath) {
    setPrevPath(path);
    setPrevValue(value);
    composingRef.current = false;
    setDraft(value);
  } else if (value !== prevValue) {
    setPrevValue(value);
    if (!composingRef.current) {
      setDraft(value);
    }
  }

  useEffect(() => {
    onDraftChange(draft);
  }, [draft, onDraftChange]);

  // Tự focus khi mở hoặc chuyển dòng, đặt con trỏ theo yêu cầu (mặc định ở cuối).
  useLayoutEffect(() => {
    const input = inputRef.current;
    if (!input) return;
    input.focus();
    if (caret === "all") {
      input.select();
    } else {
      const pos = Math.max(0, Math.min(caret, input.value.length));
      input.setSelectionRange(pos, pos);
    }
  }, [path, focusKey, caret]);

  const commitText = (raw: string) => {
    if (kind === "multiline") {
      setDraft(raw);
      onDraftChange(raw);
      onInput(raw);
      return;
    }
    if (/[\r\n]/.test(raw)) {
      const lines = typedLines(raw);
      if (line?.canSplit && lines.length > 1) {
        if (lines.every((item) => !item)) {
          setDraft("");
          onDraftChange("");
          onInput("");
          return;
        }
        if (onSplit(lines)) return;
      }
      const single = raw.replace(/\r?\n+/g, " ");
      setDraft(single);
      onDraftChange(single);
      onInput(single);
      return;
    }
    setDraft(raw);
    onDraftChange(raw);
    onInput(raw);
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (composingRef.current || isComposingEvent(event)) return;
    if (event.key === "Escape") {
      event.preventDefault();
      onDone();
      return;
    }
    if (kind === "formula") return;
    if (event.key === "Backspace") {
      const el = event.currentTarget;
      if (el.selectionStart === 0 && el.selectionEnd === 0 && onJoinUp(draft)) {
        event.preventDefault();
      }
    }
  };

  if (typeof document === "undefined") return null;

  return createPortal(
    <div
      role="dialog"
      aria-label={`Sửa ${label.toLowerCase()}`}
      data-text-tray=""
      style={{ bottom: inset }}
      className={`fixed inset-x-0 z-30 w-full rounded-t-2xl border-t border-border bg-surface px-3 pt-2.5 shadow-floating ${
        inset === 0 ? "pb-[max(0.75rem,env(safe-area-inset-bottom))]" : "pb-2.5"
      }`}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="min-w-0 truncate text-sm font-medium text-fg">{label}</span>
        <Button
          type="button"
          size="sm"
          variant="secondary"
          onClick={onDone}
          className="min-h-11 min-w-11 shrink-0"
        >
          Xong
        </Button>
      </div>

      {kind === "formula" ? (
        <FormulaFields
          label={label}
          value={draft}
          inputRef={inputRef}
          showLabel={false}
          touch
          onChange={(next) => {
            setDraft(next);
            onDraftChange(next);
            onInput(next);
          }}
          onKeyDown={handleKeyDown}
        />
      ) : (
        <Textarea
          ref={inputRef}
          rows={2}
          value={draft}
          aria-label={label}
          placeholder={label}
          spellCheck={false}
          className="text-base!"
          onCompositionStart={() => {
            composingRef.current = true;
          }}
          onCompositionEnd={(event) => {
            composingRef.current = false;
            commitText(event.currentTarget.value);
          }}
          onChange={(event) => {
            const next = event.target.value;
            if (composingRef.current || isComposingEvent(event)) {
              setDraft(next);
              onDraftChange(next);
              onInput(next);
              return;
            }
            commitText(next);
          }}
          onKeyDown={handleKeyDown}
        />
      )}

      {kind !== "formula" && line && line.index < line.count && (
        <div
          role="toolbar"
          aria-label={`Thao tác với ${label.toLowerCase()}`}
          onMouseDown={(event) => event.preventDefault()}
          className="mt-2 flex flex-wrap items-center gap-2"
        >
          <LineTools
            path={path}
            line={line}
            touch
            onAdd={onAddLine}
            onMoveUp={onMoveUp}
            onMoveDown={onMoveDown}
            onRemove={onRemoveLine}
          />
        </div>
      )}
    </div>,
    document.body
  );
}
