"use client";

/** Lời đọc của một cảnh, chia theo từng câu: sửa, nghe và đọc lại riêng từng câu. */
import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { SentenceAudio } from "@lecture/design-system";
import {
  editorSpans,
  normalizeSentence,
  replaceSpan,
  savedVoice,
  type Span,
} from "./narration-sentences";

/** Chờ cú bấm nút xong rồi mới chia lại câu, để nút không chạy khỏi con trỏ. */
const RESPLIT_DELAY_MS = 200;

export interface SentenceListProps {
  slideId: string;
  script: string;
  /** Các câu máy chủ đã lưu, kèm giọng nếu có. */
  saved: readonly SentenceAudio[];
  playingText: string | null;
  /** Câu đang chờ máy đọc. */
  pendingText: string | null;
  readDisabled: boolean;
  previewCost: number;
  onChange: (script: string) => void;
  onPlay: (sentence: SentenceAudio) => void;
  onStop: () => void;
  onRead: (text: string, reread: boolean) => void;
  /** Ô vừa đặt con trỏ, để ô Cách đọc lấy từ đang chọn. */
  onFocusTextarea: (element: HTMLTextAreaElement) => void;
}

export function SentenceList({
  slideId,
  script,
  saved,
  playingText,
  pendingText,
  readDisabled,
  previewCost,
  onChange,
  onPlay,
  onStop,
  onRead,
  onFocusTextarea,
}: SentenceListProps): React.JSX.Element {
  const listRef = useRef<HTMLOListElement | null>(null);
  const timerRef = useRef<number | undefined>(undefined);
  const [rows, setRows] = useState<{ script: string; spans: Span[] }>(() => ({
    script,
    spans: editorSpans(script, saved),
  }));

  // Lời đọc đổi từ nơi khác (AI viết lại, bỏ bản sửa) thì chia lại ngay.
  let current = rows;
  if (rows.script !== script) {
    current = { script, spans: editorSpans(script, saved) };
    setRows(current);
  }

  const resplit = () =>
    setRows((old) => ({ ...old, spans: editorSpans(old.script, saved) }));
  const isTyping = () =>
    document.activeElement instanceof HTMLTextAreaElement &&
    Boolean(listRef.current?.contains(document.activeElement));

  // Đang gõ thì giữ nguyên các dòng, chia lại giữa chừng sẽ làm nhảy con trỏ.
  const resplitRef = useRef(resplit);
  useEffect(() => {
    resplitRef.current = resplit;
  });
  useEffect(() => {
    if (!isTyping()) resplitRef.current();
  }, [saved]);
  useEffect(() => () => window.clearTimeout(timerRef.current), []);

  const changeRow = (index: number, text: string) => {
    const next = replaceSpan(current.script, current.spans, index, text);
    setRows(next);
    onChange(next.script);
  };

  const readRow = (row: Span) => {
    // Dòng vừa gõ có thể đã thành nhiều câu; đọc câu đầu tiên chưa có giọng trong dòng.
    const spans = editorSpans(current.script, saved);
    const inRow = spans.filter((item) => item.end > row.start && item.start < row.end);
    const span =
      inRow.find((item) => !savedVoice(current.script.slice(item.start, item.end), saved)) ??
      inRow[0] ??
      row;
    setRows({ script: current.script, spans });
    onRead(normalizeSentence(current.script.slice(span.start, span.end)), false);
  };

  return (
    <ol
      ref={listRef}
      aria-label="Các câu trong lời đọc"
      // Cao theo cửa sổ để khung xem trước vẫn đủ chỗ; nhiều câu thì cuộn bên trong.
      className="relative max-h-[34dvh] min-h-[clamp(6rem,20dvh,12rem)] cursor-text overflow-y-auto px-2 py-1.5"
      onClick={(event) => {
        // Bấm vào chỗ trống dưới các câu thì gõ tiếp ở câu cuối.
        if (event.target !== event.currentTarget) return;
        const last = [...event.currentTarget.querySelectorAll("textarea")].at(-1);
        last?.focus();
        last?.setSelectionRange(last.value.length, last.value.length);
      }}
      onBlur={() => {
        window.clearTimeout(timerRef.current);
        timerRef.current = window.setTimeout(() => {
          if (!isTyping()) resplitRef.current();
        }, RESPLIT_DELAY_MS);
      }}
    >
      {current.spans.map((span, index) => {
        const text = current.script.slice(span.start, span.end);
        const key = normalizeSentence(text);
        const voice = savedVoice(text, saved);
        return (
          <SentenceRow
            key={index}
            id={`scene-narration-${slideId}-${index + 1}`}
            number={index + 1}
            text={text}
            voiced={voice !== null}
            playing={key !== "" && playingText === key}
            pending={key !== "" && pendingText === key}
            readDisabled={readDisabled}
            previewCost={previewCost}
            onChange={(next) => changeRow(index, next)}
            onPlay={() => voice && onPlay(voice)}
            onStop={onStop}
            onRead={() => readRow(span)}
            onReread={() => onRead(key, true)}
            onFocus={onFocusTextarea}
          />
        );
      })}
    </ol>
  );
}

function SentenceRow({
  id,
  number,
  text,
  voiced,
  playing,
  pending,
  readDisabled,
  previewCost,
  onChange,
  onPlay,
  onStop,
  onRead,
  onReread,
  onFocus,
}: {
  id: string;
  number: number;
  text: string;
  voiced: boolean;
  playing: boolean;
  pending: boolean;
  readDisabled: boolean;
  previewCost: number;
  onChange: (text: string) => void;
  onPlay: () => void;
  onStop: () => void;
  onRead: () => void;
  onReread: () => void;
  onFocus: (element: HTMLTextAreaElement) => void;
}) {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  // Trình duyệt chưa có field-sizing thì tự đặt chiều cao theo chữ.
  useLayoutEffect(() => {
    const element = textareaRef.current;
    if (!element || CSS.supports("field-sizing", "content")) return;
    element.style.height = "auto";
    element.style.height = `${element.scrollHeight}px`;
  }, [text]);

  const costText = previewCost > 0 ? ` (${previewCost} credit)` : "";
  const empty = !text.trim();

  return (
    <li
      className={`group flex items-start gap-2 rounded-lg px-2 transition-colors focus-within:bg-surface-muted ${
        playing ? "bg-brand-subtle" : "hover:bg-surface-muted"
      }`}
    >
      <span
        aria-hidden="true"
        className={`my-2 w-1 shrink-0 self-stretch rounded-full ${
          voiced ? "bg-fg" : "bg-border-strong opacity-60"
        }`}
      />
      <textarea
        ref={textareaRef}
        id={id}
        aria-label={`Câu ${number}`}
        aria-describedby={`${id}-status`}
        rows={1}
        value={text}
        onChange={(event) => onChange(event.target.value)}
        onFocus={(event) => onFocus(event.currentTarget)}
        placeholder={number === 1 ? "Nhập lời đọc cho cảnh này..." : undefined}
        className="block min-w-0 flex-1 resize-none overflow-hidden bg-transparent py-1.5 text-base leading-relaxed text-fg outline-none [field-sizing:content] placeholder:text-fg-muted disabled:opacity-60"
      />
      <span id={`${id}-status`} className="sr-only">
        {voiced ? "Đã có giọng" : "Chưa có giọng"}
      </span>
      {!empty && (
        <div className="flex shrink-0 items-center py-1">
          {voiced && (
            <IconButton
              label={`Đọc lại câu ${number}${costText}`}
              title={`Đọc lại câu này${costText}`}
              disabled={readDisabled}
              spinning={pending}
              // Chỉ hiện khi trỏ vào hoặc đang sửa câu đó; màn hình cảm ứng thì luôn hiện.
              className={
                pending
                  ? ""
                  : "opacity-0 group-focus-within:opacity-100 group-hover:opacity-100 focus-visible:opacity-100 [@media(hover:none)]:opacity-100"
              }
              onClick={onReread}
            >
              <path
                d="M13 8a5 5 0 1 1-1.6-3.7M13 1.8v3h-3"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.6"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </IconButton>
          )}
          {voiced ? (
            <IconButton
              label={playing ? `Dừng câu ${number}` : `Nghe câu ${number}`}
              title={playing ? "Dừng" : "Nghe câu này"}
              onClick={playing ? onStop : onPlay}
            >
              {playing ? (
                <path d="M4 3.5h3v9H4zM9 3.5h3v9H9z" fill="currentColor" />
              ) : (
                <path d="M4.5 2.7v10.6a.6.6 0 0 0 .9.5l8.2-5.3a.6.6 0 0 0 0-1L5.4 2.2a.6.6 0 0 0-.9.5Z" fill="currentColor" />
              )}
            </IconButton>
          ) : (
            <button
              type="button"
              disabled={readDisabled}
              aria-busy={pending}
              aria-label={`Tạo giọng câu ${number}${costText}`}
              onClick={onRead}
              className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-lg px-2 text-xs font-medium text-fg-secondary hover:bg-surface hover:text-fg disabled:cursor-not-allowed disabled:opacity-50"
            >
              {pending && <Spinner />}
              Tạo giọng{costText}
            </button>
          )}
        </div>
      )}
    </li>
  );
}

function Spinner() {
  return (
    <span
      aria-hidden="true"
      className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent"
    />
  );
}

function IconButton({
  label,
  title,
  disabled = false,
  spinning = false,
  className = "",
  onClick,
  children,
}: {
  label: string;
  title: string;
  disabled?: boolean;
  spinning?: boolean;
  className?: string;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      aria-busy={spinning}
      title={title}
      disabled={disabled}
      onClick={onClick}
      className={`inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg text-fg-secondary transition-opacity hover:bg-surface hover:text-fg disabled:cursor-not-allowed ${className}`}
    >
      {spinning ? (
        <Spinner />
      ) : (
        <svg viewBox="0 0 16 16" className="h-4 w-4" aria-hidden="true">
          {children}
        </svg>
      )}
    </button>
  );
}
