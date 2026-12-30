/** Khối Đoạn trích có chú giải: phần vẽ slide (web & Remotion) và khung sửa ở cột phải. */
import React, { useId, useRef } from "react";
import type { BlockEditorProps, ElementRenderContext } from "@lecture/design-system";
import {
  EXCERPT_LIMITS,
  EXCERPT_SIZES,
  markLine,
  type AnnotatedExcerptElement,
  type ExcerptNote,
} from "./excerpt";

/** Chuyển mã màu hex 6 chữ số sang rgba để làm nền tô nhẹ, đảm bảo độ tương phản trên mọi bảng màu. */
function withAlpha(hex: string, alpha: number, fallback: string): string {
  const match = /^#([0-9a-fA-F]{6})$/.exec(hex.trim());
  if (!match) return fallback;
  const num = parseInt(match[1], 16);
  const r = (num >> 16) & 255;
  const g = (num >> 8) & 255;
  const b = num & 255;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

/** Phần vẽ trên slide và video: thuần hàm, không dùng trạng thái hay hiệu ứng. */
export function AnnotatedExcerpt({
  element,
  ctx,
}: {
  element: AnnotatedExcerptElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth } = ctx;
  const s = EXCERPT_SIZES;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const invertedText = theme.is_dark ? theme.background_color : theme.surface_color;
  const highlightBg = withAlpha(
    theme.accent_color,
    theme.is_dark ? 0.24 : 0.15,
    theme.background_color
  );

  const title = element.title?.trim() ?? "";
  const author = element.author?.trim() ?? "";
  const hasHeader = Boolean(title || author);
  const hasNotes = element.notes.length > 0;
  const twoCol = hasNotes && contentWidth >= s.twoColMinWidth;
  const numPx = Math.max(18, bodyPx(s.noteNumSize));
  const badgePx = Math.max(14, bodyPx(s.badgeFontSize + 5));

  return (
    <div
      data-element="literature.annotated_excerpt"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderLeft: `${Math.max(4, bodyPx(s.borderLeft))}px solid ${theme.primary_color}`,
        borderRadius: bodyPx(s.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        fontFamily: theme.font_family,
        color: theme.text_color,
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      {hasHeader && (
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "baseline",
            justifyContent: "space-between",
            gap: bodyPx(12),
            paddingBottom: bodyPx(s.headerPadBottom),
            borderBottom: `1px solid ${border}`,
          }}
        >
          {title && (
            <div
              style={{
                fontSize: bodyTextPx(s.titleFontSize),
                fontWeight: 700,
                lineHeight: s.titleLineHeight,
                color: theme.primary_color,
              }}
            >
              {title}
            </div>
          )}
          {author && (
            <div
              style={{
                fontSize: bodyTextPx(s.authorFontSize),
                fontStyle: "italic",
                lineHeight: s.authorLineHeight,
                color: theme.muted_text_color,
              }}
            >
              — {author}
            </div>
          )}
        </div>
      )}

      <div
        style={{
          display: "grid",
          gridTemplateColumns: twoCol
            ? `minmax(0, ${s.leftColRatio}fr) minmax(0, ${s.rightColRatio}fr)`
            : "minmax(0, 1fr)",
          gap: twoCol ? bodyPx(s.colGap) : bodyPx(s.sectionGap),
          alignItems: "start",
        }}
      >
        <div
          style={{
            minWidth: 0,
            display: "flex",
            flexDirection: "column",
            gap: bodyPx(s.lineGap),
          }}
        >
          {element.lines.map((line, lineIdx) => {
            if (!line.trim()) {
              return (
                <div
                  key={lineIdx}
                  aria-hidden="true"
                  style={{ height: bodyPx(s.stanzaGap) }}
                />
              );
            }
            const parts = markLine(line, element.notes);
            return (
              <div
                key={lineIdx}
                style={{
                  fontSize: bodyTextPx(s.lineFontSize),
                  lineHeight: s.lineLineHeight,
                  color: theme.text_color,
                  whiteSpace: "pre-wrap",
                }}
              >
                {parts.map((part, partIdx) =>
                  part.note === null ? (
                    <React.Fragment key={partIdx}>{part.text}</React.Fragment>
                  ) : (
                    <span
                      key={partIdx}
                      style={{
                        backgroundColor: highlightBg,
                        borderBottom: `${Math.max(2, bodyPx(2))}px solid ${theme.accent_color}`,
                        borderRadius: bodyPx(4),
                        padding: `0 ${bodyPx(4)}px`,
                      }}
                    >
                      {part.text}
                      <sup
                        style={{
                          display: "inline-flex",
                          alignItems: "center",
                          justifyContent: "center",
                          minWidth: badgePx,
                          height: badgePx,
                          marginLeft: bodyPx(4),
                          padding: `0 ${bodyPx(3)}px`,
                          borderRadius: "9999px",
                          backgroundColor: theme.primary_color,
                          color: invertedText,
                          fontSize: bodyTextPx(s.badgeFontSize),
                          fontWeight: 800,
                          lineHeight: 1,
                          verticalAlign: "super",
                        }}
                      >
                        {part.note + 1}
                      </sup>
                    </span>
                  )
                )}
              </div>
            );
          })}
        </div>

        {hasNotes && (
          <div
            style={{
              minWidth: 0,
              display: "flex",
              flexDirection: "column",
              gap: bodyPx(s.noteGap),
            }}
          >
            {element.notes.map((note, idx) => (
              <div
                key={idx}
                style={{
                  boxSizing: "border-box",
                  backgroundColor: theme.background_color,
                  border: `1px solid ${border}`,
                  borderRadius: bodyPx(10),
                  padding: `${bodyPx(s.notePadY)}px ${bodyPx(s.notePadX)}px`,
                  display: "flex",
                  alignItems: "flex-start",
                  gap: bodyPx(s.noteNumGap),
                }}
              >
                <span
                  style={{
                    width: numPx,
                    height: numPx,
                    borderRadius: "50%",
                    flexShrink: 0,
                    display: "inline-flex",
                    alignItems: "center",
                    justifyContent: "center",
                    backgroundColor: theme.primary_color,
                    color: invertedText,
                    fontSize: bodyTextPx(s.badgeFontSize),
                    fontWeight: 800,
                    lineHeight: 1,
                    marginTop: bodyPx(2),
                  }}
                >
                  {idx + 1}
                </span>
                <div
                  style={{
                    flex: 1,
                    minWidth: 0,
                    fontSize: bodyTextPx(s.noteFontSize),
                    lineHeight: s.noteLineHeight,
                    color: theme.text_color,
                  }}
                >
                  {note.target.trim() && (
                    <strong style={{ color: theme.primary_color, fontWeight: 700 }}>
                      {note.target.trim()}
                      {note.text.trim() ? ": " : ""}
                    </strong>
                  )}
                  <span>{note.text.trim()}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

const CONTROL_CLASS =
  "w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-fg placeholder:text-fg-muted transition-colors hover:border-border-strong focus:border-brand-text focus:outline-none";
const ERROR_CONTROL_CLASS = "border-danger focus:border-danger";
const SECONDARY_BTN_CLASS =
  "inline-flex cursor-pointer items-center justify-center rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-fg transition-all duration-150 hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50";
const GHOST_BTN_CLASS =
  "inline-flex cursor-pointer items-center justify-center rounded-lg bg-transparent px-3 py-1.5 text-xs font-medium text-fg-secondary transition-all duration-150 hover:bg-surface-muted hover:text-fg disabled:cursor-not-allowed disabled:opacity-50";

/** Khung sửa ở cột phải trang Slide. */
export function AnnotatedExcerptEditor({
  value,
  problems,
  onChange,
}: BlockEditorProps<AnnotatedExcerptElement>) {
  const baseId = useId();
  const excerptRef = useRef<HTMLTextAreaElement>(null);

  const errors = new Map<string, string>();
  for (const problem of problems) {
    if (!errors.has(problem.path)) {
      errors.set(problem.path, problem.message);
    }
  }

  const titleId = `${baseId}-title`;
  const authorId = `${baseId}-author`;
  const linesId = `${baseId}-lines`;
  const titleErr = errors.get("title");
  const authorErr = errors.get("author");
  const linesErr = errors.get("lines");
  const notesErr = errors.get("notes");

  const canAddNote = value.notes.length < EXCERPT_LIMITS.maxNotes;

  function updateNote(idx: number, patch: Partial<ExcerptNote>) {
    onChange({
      ...value,
      notes: value.notes.map((note, i) => (i === idx ? { ...note, ...patch } : note)),
    });
  }

  function handleAddNote() {
    if (!canAddNote) return;
    let selected = "";
    const el = excerptRef.current;
    if (el && el.selectionStart !== el.selectionEnd) {
      // Lấy dòng đầu của vùng đang bôi đen để khớp được trong một dòng của đoạn trích.
      selected = el.value
        .slice(el.selectionStart, el.selectionEnd)
        .split(/\r?\n/)[0]
        .trim();
    }
    onChange({
      ...value,
      notes: [...value.notes, { target: selected, text: "" }],
    });
  }

  function handleRemoveNote(idx: number) {
    onChange({
      ...value,
      notes: value.notes.filter((_, i) => i !== idx),
    });
  }

  return (
    <div className="space-y-3">
      <div>
        <div className="mb-1.5 flex items-baseline justify-between gap-2">
          <label htmlFor={titleId} className="block text-xs font-medium text-fg-secondary">
            Tên đoạn trích
          </label>
          <span className="text-[11px] text-fg-muted">Không bắt buộc</span>
        </div>
        <input
          id={titleId}
          type="text"
          value={value.title ?? ""}
          placeholder="Ví dụ: Việt Bắc"
          aria-invalid={titleErr ? true : undefined}
          aria-describedby={titleErr ? `${titleId}-err` : undefined}
          className={`${CONTROL_CLASS} ${titleErr ? ERROR_CONTROL_CLASS : ""}`.trim()}
          onChange={(e) =>
            onChange({ ...value, title: e.target.value === "" ? undefined : e.target.value })
          }
        />
        {titleErr && (
          <p id={`${titleId}-err`} className="mt-1 text-xs text-danger">
            {titleErr}
          </p>
        )}
      </div>

      <div>
        <div className="mb-1.5 flex items-baseline justify-between gap-2">
          <label htmlFor={authorId} className="block text-xs font-medium text-fg-secondary">
            Tác giả
          </label>
          <span className="text-[11px] text-fg-muted">Không bắt buộc</span>
        </div>
        <input
          id={authorId}
          type="text"
          value={value.author ?? ""}
          placeholder="Ví dụ: Tố Hữu"
          aria-invalid={authorErr ? true : undefined}
          aria-describedby={authorErr ? `${authorId}-err` : undefined}
          className={`${CONTROL_CLASS} ${authorErr ? ERROR_CONTROL_CLASS : ""}`.trim()}
          onChange={(e) =>
            onChange({ ...value, author: e.target.value === "" ? undefined : e.target.value })
          }
        />
        {authorErr && (
          <p id={`${authorId}-err`} className="mt-1 text-xs text-danger">
            {authorErr}
          </p>
        )}
      </div>

      <div>
        <div className="mb-1.5 flex items-baseline justify-between gap-2">
          <label htmlFor={linesId} className="block text-xs font-medium text-fg-secondary">
            Đoạn trích
          </label>
          <span className="text-[11px] text-fg-muted">Mỗi dòng một câu thơ, dòng trống ngắt khổ</span>
        </div>
        <textarea
          ref={excerptRef}
          id={linesId}
          rows={6}
          value={value.lines.join("\n")}
          placeholder="Nhập đoạn thơ hoặc đoạn văn..."
          aria-invalid={linesErr ? true : undefined}
          aria-describedby={linesErr ? `${linesId}-err` : undefined}
          className={`${CONTROL_CLASS} ${linesErr ? ERROR_CONTROL_CLASS : ""}`.trim()}
          onChange={(e) =>
            onChange({
              ...value,
              lines: e.target.value.replace(/\r\n/g, "\n").split("\n"),
            })
          }
        />
        {linesErr && (
          <p id={`${linesId}-err`} className="mt-1 text-xs text-danger">
            {linesErr}
          </p>
        )}
      </div>

      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-medium text-fg-secondary">
            Chú giải ({value.notes.length}/{EXCERPT_LIMITS.maxNotes})
          </span>
          <button
            type="button"
            disabled={!canAddNote}
            className={SECONDARY_BTN_CLASS}
            onClick={handleAddNote}
          >
            Thêm chú giải
          </button>
        </div>
        {notesErr && <p className="text-xs text-danger">{notesErr}</p>}

        <div className="space-y-2">
          {value.notes.map((note, idx) => {
            const targetId = `${baseId}-note-${idx}-target`;
            const textId = `${baseId}-note-${idx}-text`;
            const targetErr = errors.get(`notes.${idx}.target`);
            const textErr = errors.get(`notes.${idx}.text`);

            return (
              <div
                key={idx}
                className="space-y-2 rounded-lg border border-border/70 bg-canvas-subtle/40 p-2.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-fg-secondary">
                    Chú giải {idx + 1}
                  </span>
                  <button
                    type="button"
                    aria-label={`Xóa chú giải ${idx + 1}`}
                    className={GHOST_BTN_CLASS}
                    onClick={() => handleRemoveNote(idx)}
                  >
                    Xóa
                  </button>
                </div>

                <div>
                  <div className="mb-1.5 flex items-baseline justify-between gap-2">
                    <label
                      htmlFor={targetId}
                      className="block text-xs font-medium text-fg-secondary"
                    >
                      Cụm từ
                    </label>
                  </div>
                  <input
                    id={targetId}
                    type="text"
                    value={note.target}
                    placeholder="Cụm từ có trong đoạn trích"
                    aria-invalid={targetErr ? true : undefined}
                    aria-describedby={targetErr ? `${targetId}-err` : undefined}
                    className={`${CONTROL_CLASS} ${targetErr ? ERROR_CONTROL_CLASS : ""}`.trim()}
                    onChange={(e) => updateNote(idx, { target: e.target.value })}
                  />
                  {targetErr && (
                    <p id={`${targetId}-err`} className="mt-1 text-xs text-danger">
                      {targetErr}
                    </p>
                  )}
                </div>

                <div>
                  <div className="mb-1.5 flex items-baseline justify-between gap-2">
                    <label
                      htmlFor={textId}
                      className="block text-xs font-medium text-fg-secondary"
                    >
                      Chú giải
                    </label>
                  </div>
                  <textarea
                    id={textId}
                    rows={2}
                    value={note.text}
                    placeholder="Giải thích nghĩa hoặc biện pháp tu từ"
                    aria-invalid={textErr ? true : undefined}
                    aria-describedby={textErr ? `${textId}-err` : undefined}
                    className={`${CONTROL_CLASS} ${textErr ? ERROR_CONTROL_CLASS : ""}`.trim()}
                    onChange={(e) => updateNote(idx, { text: e.target.value })}
                  />
                  {textErr && (
                    <p id={`${textId}-err`} className="mt-1 text-xs text-danger">
                      {textErr}
                    </p>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
