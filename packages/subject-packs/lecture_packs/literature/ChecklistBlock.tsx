/** Khối Bảng kiểm: phần vẽ slide (web & Remotion) và khung sửa ở cột phải. */
import React, { useId } from "react";
import type { BlockEditorProps, ElementRenderContext } from "@lecture/design-system";
import {
  CHECKLIST_LIMITS,
  CHECKLIST_SIZES,
  type ChecklistElement,
} from "./checklist";

/** Phần vẽ trên slide và video: thuần hàm, không dùng trạng thái hay hiệu ứng. */
export function Checklist({
  element,
  ctx,
}: {
  element: ChecklistElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx } = ctx;
  const s = CHECKLIST_SIZES;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const title = element.title?.trim() || "Bảng kiểm";
  const boxPx = Math.max(14, bodyPx(s.boxSize));

  return (
    <div
      data-element="literature.checklist"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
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

      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: bodyPx(s.rowGap),
        }}
      >
        {element.items.map((item, idx) => (
          <div
            key={idx}
            style={{
              boxSizing: "border-box",
              backgroundColor: theme.background_color,
              border: `1px solid ${border}`,
              borderRadius: bodyPx(12),
              padding: `${bodyPx(s.rowPadY)}px ${bodyPx(s.rowPadX)}px`,
              display: "flex",
              alignItems: "flex-start",
              gap: bodyPx(s.boxGap),
            }}
          >
            <span
              aria-hidden="true"
              style={{
                width: boxPx,
                height: boxPx,
                marginTop: bodyPx(4),
                flexShrink: 0,
                boxSizing: "border-box",
                borderRadius: bodyPx(5),
                border: `${Math.max(2, bodyPx(2.5))}px solid ${theme.primary_color}`,
                backgroundColor: theme.surface_color,
              }}
            />
            <div
              style={{
                flex: 1,
                minWidth: 0,
                fontSize: bodyTextPx(s.textFontSize),
                lineHeight: s.textLineHeight,
                color: theme.text_color,
              }}
            >
              {item}
            </div>
          </div>
        ))}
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
export function ChecklistEditor({
  value,
  problems,
  onChange,
}: BlockEditorProps<ChecklistElement>) {
  const baseId = useId();
  const errors = new Map<string, string>();
  for (const problem of problems) {
    if (!errors.has(problem.path)) {
      errors.set(problem.path, problem.message);
    }
  }

  const titleId = `${baseId}-title`;
  const titleErr = errors.get("title");
  const itemsErr = errors.get("items");
  const canAdd = value.items.length < CHECKLIST_LIMITS.maxItems;
  const canRemove = value.items.length > CHECKLIST_LIMITS.minItems;

  return (
    <div className="space-y-3">
      <div>
        <div className="mb-1.5 flex items-baseline justify-between gap-2">
          <label htmlFor={titleId} className="block text-xs font-medium text-fg-secondary">
            Tiêu đề
          </label>
          <span className="text-[11px] text-fg-muted">Không bắt buộc</span>
        </div>
        <input
          id={titleId}
          type="text"
          value={value.title ?? ""}
          placeholder="Ví dụ: Bảng kiểm đoạn văn"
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

      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-medium text-fg-secondary">
            Tiêu chí ({value.items.length}/{CHECKLIST_LIMITS.maxItems})
          </span>
          <button
            type="button"
            disabled={!canAdd}
            className={SECONDARY_BTN_CLASS}
            onClick={() =>
              onChange({
                ...value,
                items: [...value.items, ""],
              })
            }
          >
            Thêm tiêu chí
          </button>
        </div>
        {itemsErr && <p className="text-xs text-danger">{itemsErr}</p>}

        <div className="space-y-2">
          {value.items.map((item, idx) => {
            const itemId = `${baseId}-item-${idx}`;
            const itemErr = errors.get(`items.${idx}`);

            return (
              <div key={idx} className="flex items-start gap-2">
                <div className="min-w-0 flex-1">
                  <div className="mb-1.5 flex items-baseline justify-between gap-2">
                    <label
                      htmlFor={itemId}
                      className="block text-xs font-medium text-fg-secondary"
                    >
                      Tiêu chí {idx + 1}
                    </label>
                  </div>
                  <input
                    id={itemId}
                    type="text"
                    value={item}
                    placeholder="Nhập tiêu chí đánh giá"
                    aria-invalid={itemErr ? true : undefined}
                    aria-describedby={itemErr ? `${itemId}-err` : undefined}
                    className={`${CONTROL_CLASS} ${itemErr ? ERROR_CONTROL_CLASS : ""}`.trim()}
                    onChange={(e) =>
                      onChange({
                        ...value,
                        items: value.items.map((cur, i) => (i === idx ? e.target.value : cur)),
                      })
                    }
                  />
                  {itemErr && (
                    <p id={`${itemId}-err`} className="mt-1 text-xs text-danger">
                      {itemErr}
                    </p>
                  )}
                </div>
                <button
                  type="button"
                  disabled={!canRemove}
                  aria-label={`Xóa tiêu chí ${idx + 1}`}
                  className={`${GHOST_BTN_CLASS} mt-6 shrink-0`}
                  onClick={() =>
                    onChange({
                      ...value,
                      items: value.items.filter((_, i) => i !== idx),
                    })
                  }
                >
                  Xóa
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
