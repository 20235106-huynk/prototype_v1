"use client";

/**
 * Sửa chữ ngay trên slide: bấm vào chữ là gõ được. Enter thêm ý mới, Backspace ở đầu dòng nối
 * lên dòng trên. Công thức mở một ô nhập nhỏ bên dưới, slide vẽ lại theo từng phím gõ.
 */
import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import {
  SlideTextEditorContext,
  type SlideSpec,
  type SlideTextEditorProps,
} from "@lecture/design-system";
import { getLatexBraceWarning } from "@/lib/formula";
import { FieldLabel, Textarea } from "@/ui";
import {
  addToList,
  emptyRule,
  joinLineUp,
  listOf,
  moveLineUp,
  readText,
  removeFromList,
  replaceLine,
  textLabel,
  writeText,
} from "./slide-text";

/** Chỗ cần đặt con trỏ sau khi slide đổi; "all" là chọn hết chữ để gõ đè. */
export interface TextFocus {
  path: string;
  caret: number | "all";
}

interface EditingApi {
  slide: SlideSpec;
  /** Vị trí công thức đang mở ô nhập. */
  formulaPath: string | null;
  openFormula: (path: string) => void;
  onFocus: (path: string) => void;
  onBlur: (path: string, host: HTMLElement) => void;
  onInput: (path: string, text: string) => void;
  /** Thay một dòng bằng nhiều dòng rồi đặt con trỏ ở đầu dòng cuối. */
  onLines: (path: string, lines: string[], caret: number) => boolean;
  onJoinUp: (path: string, text: string) => boolean;
}

const EditingContext = createContext<EditingApi | null>(null);

const MARK =
  "rounded-[6px] outline-offset-[6px] outline-[#0ea5e9] hover:outline-3 hover:outline-dashed";
const TEXT_CLASS = `${MARK} cursor-text`;
const HOST_CLASS = `${MARK} cursor-text whitespace-pre-wrap focus:outline-4 focus:outline-solid empty:before:opacity-50 empty:before:content-[attr(data-placeholder)]`;

/** Trình duyệt chèn khoảng trắng cứng và một dấu xuống dòng thừa ở cuối, chữ lưu lại thì không. */
const hostText = (host: HTMLElement) =>
  (host.textContent ?? "").replace(/\xa0/g, " ").replace(/\n$/, "");

/** Vị trí con trỏ tính theo số ký tự từ đầu ô; null khi con trỏ ở ngoài ô. */
function caretRange(host: HTMLElement): { start: number; end: number } | null {
  const selection = window.getSelection();
  if (!selection || selection.rangeCount === 0) return null;
  const range = selection.getRangeAt(0);
  if (!host.contains(range.startContainer) || !host.contains(range.endContainer)) return null;
  const before = document.createRange();
  before.setStart(host, 0);
  before.setEnd(range.startContainer, range.startOffset);
  const start = before.toString().length;
  return { start, end: start + range.toString().length };
}

function placeCaret(host: HTMLElement, caret: number | "all") {
  host.focus();
  const range = document.createRange();
  range.selectNodeContents(host);
  if (caret !== "all") {
    const text = host.firstChild;
    if (text) range.setStart(text, Math.min(caret, text.textContent?.length ?? 0));
    range.collapse(true);
  }
  const selection = window.getSelection();
  selection?.removeAllRanges();
  selection?.addRange(range);
}

function SlideTextField(props: SlideTextEditorProps) {
  return props.kind === "formula" ? <FormulaText {...props} /> : <PlainText {...props} />;
}

function FormulaText({ path, block, children }: SlideTextEditorProps) {
  const api = useContext(EditingContext)!;
  const open = () => api.openFormula(path);
  return (
    <span
      role="button"
      tabIndex={0}
      data-slide-text={path}
      aria-label={`Sửa ${textLabel(api.slide, path).toLowerCase()}`}
      aria-expanded={api.formulaPath === path}
      onClick={open}
      onKeyDown={(event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        open();
      }}
      className={`${MARK} cursor-pointer focus-visible:outline-4 focus-visible:outline-solid ${
        block ? "block" : ""
      } ${api.formulaPath === path ? "outline-4 outline-solid" : ""}`}
    >
      {children}
    </span>
  );
}

function PlainText({ path, value, kind, children }: SlideTextEditorProps) {
  const api = useContext(EditingContext)!;
  const hostRef = useRef<HTMLSpanElement | null>(null);
  const [editing, setEditing] = useState(false);
  // Chữ có công thức hay nhãn mặc định được vẽ khác chữ gốc: bấm vào mới đổi sang chữ gốc.
  const drawn = children !== undefined && children !== value;
  const showHost = editing || !drawn;
  const label = textLabel(api.slide, path);

  // React không quản chữ bên trong ô, nhờ vậy bộ gõ tiếng Việt không bị ngắt giữa chừng.
  useLayoutEffect(() => {
    const host = hostRef.current;
    if (host && hostText(host) !== value) host.textContent = value;
  }, [value, showHost]);

  const startRef = useRef(false);
  useLayoutEffect(() => {
    if (!startRef.current || !hostRef.current) return;
    startRef.current = false;
    placeCaret(hostRef.current, value.length);
  });

  if (!showHost) {
    const start = () => {
      startRef.current = true;
      setEditing(true);
    };
    return (
      <span
        // Khác key với ô gõ để React không dùng lại thẻ còn chữ gốc bên trong.
        key="drawn"
        role="button"
        tabIndex={0}
        data-slide-text={path}
        aria-label={`Sửa ${label.toLowerCase()}`}
        onClick={start}
        onKeyDown={(event) => {
          if (event.key !== "Enter" && event.key !== " ") return;
          event.preventDefault();
          start();
        }}
        className={`${TEXT_CLASS} focus-visible:outline-4 focus-visible:outline-solid`}
      >
        {children}
      </span>
    );
  }

  const splitAtCaret = (host: HTMLElement): [string, string] => {
    const text = hostText(host);
    const caret = caretRange(host) ?? { start: text.length, end: text.length };
    return [text.slice(0, caret.start), text.slice(caret.end)];
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLSpanElement>) => {
    // Đang ghép dấu thì phím Enter hay Backspace là của bộ gõ.
    if (event.nativeEvent.isComposing) return;
    const host = event.currentTarget;
    if (event.key === "Escape") {
      event.preventDefault();
      host.blur();
    } else if (event.key === "Enter" && kind !== "multiline") {
      event.preventDefault();
      const [before, after] = splitAtCaret(host);
      if (!listOf(api.slide, path)?.canSplit) host.blur();
      // Dòng đang trống thì Enter không tạo thêm dòng trống nữa.
      else if (before || after) api.onLines(path, [before, after], 0);
    } else if (event.key === "Backspace") {
      const caret = caretRange(host);
      if (caret?.start === 0 && caret.end === 0 && api.onJoinUp(path, hostText(host))) {
        event.preventDefault();
      }
    }
  };

  const handlePaste = (event: React.ClipboardEvent<HTMLSpanElement>) => {
    if (kind === "multiline") return;
    const lines = event.clipboardData
      .getData("text/plain")
      .split(/\r?\n/)
      .map((line) => line.replace(/^\s*[•▸*-]\s+/, "").trim())
      .filter(Boolean);
    if (lines.length < 2) return;
    event.preventDefault();
    const [before, after] = splitAtCaret(event.currentTarget);
    const last = lines.length - 1;
    const next = lines.map(
      (line, index) => (index === 0 ? before : "") + line + (index === last ? after : "")
    );
    if (!api.onLines(path, next, next[last].length - after.length)) {
      document.execCommand("insertText", false, lines.join(" "));
    }
  };

  return (
    <span
      key="host"
      ref={hostRef}
      role="textbox"
      aria-label={label}
      aria-multiline={kind === "multiline"}
      contentEditable="plaintext-only"
      spellCheck={false}
      data-slide-text={path}
      data-placeholder={label}
      onFocus={() => {
        setEditing(true);
        api.onFocus(path);
      }}
      onBlur={(event) => {
        setEditing(false);
        api.onBlur(path, event.currentTarget);
      }}
      onInput={(event) => {
        const host = event.currentTarget;
        // Xóa hết chữ thì trình duyệt hay để lại một thẻ xuống dòng, làm mất chữ gợi ý.
        if (!hostText(host) && host.firstChild) host.textContent = "";
        api.onInput(path, hostText(host));
      }}
      onKeyDown={handleKeyDown}
      onPaste={handlePaste}
      className={HOST_CLASS}
    />
  );
}

export function SlideTextEditing({
  slide,
  onChange,
  focus,
  onFocusHandled,
  children,
}: {
  slide: SlideSpec;
  onChange: (next: SlideSpec) => void;
  /** Đoạn chữ cần mở ngay, dùng khi vừa thêm từ cột phải. */
  focus: TextFocus | null;
  onFocusHandled: () => void;
  children: React.ReactNode;
}): React.JSX.Element {
  const rootRef = useRef<HTMLDivElement | null>(null);
  const slideRef = useRef(slide);
  slideRef.current = slide;
  const pendingRef = useRef<TextFocus | null>(null);
  const [activePath, setActivePath] = useState<string | null>(null);
  const [formulaPath, setFormulaPath] = useState<string | null>(null);

  const findText = useCallback(
    (path: string) =>
      rootRef.current?.querySelector<HTMLElement>(`[data-slide-text="${path}"]`) ?? null,
    []
  );

  const openText = useCallback(
    ({ path, caret }: TextFocus) => {
      const target = findText(path);
      if (!target) return;
      if (target.isContentEditable) placeCaret(target, caret);
      else target.click();
    },
    [findText]
  );

  // Đặt con trỏ sau khi các ô đã nhận chữ mới.
  useLayoutEffect(() => {
    if (!pendingRef.current) return;
    const pending = pendingRef.current;
    pendingRef.current = null;
    openText(pending);
  });

  useEffect(() => {
    if (!focus) return;
    openText(focus);
    onFocusHandled();
  }, [focus, openText, onFocusHandled]);

  // Sang slide khác thì đóng ô công thức của slide cũ.
  useEffect(() => {
    setFormulaPath(null);
    setActivePath(null);
  }, [slide.slide_id]);

  const change = (next: SlideSpec, pending: TextFocus | null = null) => {
    pendingRef.current = pending;
    slideRef.current = next;
    onChange(next);
  };

  const removeEmptyLine = (path: string, slideId: string) => {
    const current = slideRef.current;
    if (current.slide_id !== slideId || readText(current, path).trim()) return;
    const removed = listOf(current, path);
    if (!removed || removed.index >= removed.count) return;
    // Các dòng dưới dồn lên một số, nên con trỏ vừa bấm vào dòng dưới phải dời theo.
    const host = document.activeElement as HTMLElement | null;
    const nextPath = host?.dataset?.slideText;
    const next = nextPath ? listOf(current, nextPath) : null;
    const shifted = next && next.path === removed.path && next.index > removed.index;
    change(
      removeFromList(current, path),
      shifted && host
        ? { path: `${next.path}.${next.index - 1}`, caret: caretRange(host)?.start ?? 0 }
        : null
    );
  };

  const api: EditingApi = {
    slide,
    formulaPath,
    openFormula: setFormulaPath,
    onFocus: (path) => {
      setFormulaPath(null);
      setActivePath(path);
    },
    onBlur: (path, host) => {
      setActivePath((current) => (current === path ? null : current));
      const current = slideRef.current;
      if (hostText(host).trim()) return;
      const rule = emptyRule(current, path);
      if (rule === "keep") host.textContent = readText(current, path);
      else if (rule === "clear") change(writeText(current, path, ""));
      else {
        // Ý trong khối chưa ghi chữ trống vào slide, nên ghi lại chữ trống trước khi bỏ dòng.
        change(writeText(current, path, ""));
        // Chờ con trỏ sang chỗ mới rồi mới bỏ dòng.
        setTimeout(() => removeEmptyLine(path, current.slide_id), 0);
      }
    },
    onInput: (path, text) => {
      const current = slideRef.current;
      // Ô vừa bị xóa hết chữ thường sắp được gõ lại, nên chờ rời ô mới bỏ nó khỏi slide.
      if (!text && (path.startsWith("elements.") || !listOf(current, path))) return;
      change(writeText(current, path, text));
    },
    onLines: (path, lines, caret) => {
      const next = replaceLine(slideRef.current, path, lines);
      const list = listOf(slideRef.current, path);
      if (!next || !list) return false;
      const target = `${list.path}.${list.index + lines.length - 1}`;
      // Dòng mới của khối có sẵn chữ mẫu thì chọn hết để gõ đè.
      const filled = !lines[lines.length - 1] && Boolean(readText(next, target));
      change(next, { path: target, caret: filled ? "all" : caret });
      return true;
    },
    onJoinUp: (path, text) => {
      const joined = joinLineUp(slideRef.current, path, text);
      if (!joined) return false;
      change(joined.slide, { path: joined.path, caret: joined.caret });
      return true;
    },
  };

  const closeFormula = (path: string, text: string) => {
    setFormulaPath(null);
    if (!text.trim() && emptyRule(slideRef.current, path) === "clear") {
      change(writeText(slideRef.current, path, ""));
    }
  };

  return (
    <div ref={rootRef} className="relative">
      <SlideTextEditorContext.Provider value={SlideTextField}>
        <EditingContext.Provider value={api}>{children}</EditingContext.Provider>
      </SlideTextEditorContext.Provider>
      {activePath && listOf(slide, activePath) && (
        <LineToolbar
          key={activePath}
          slide={slide}
          path={activePath}
          findText={findText}
          onAdd={() => {
            const added = addToList(slideRef.current, activePath);
            if (added) change(added.slide, { path: added.path, caret: "all" });
          }}
          onMoveUp={() => {
            const list = listOf(slideRef.current, activePath);
            if (!list) return;
            change(moveLineUp(slideRef.current, activePath), {
              path: `${list.path}.${list.index - 1}`,
              caret: readText(slideRef.current, activePath).length,
            });
          }}
          onRemove={() => {
            const host = findText(activePath);
            const next = removeFromList(slideRef.current, activePath);
            host?.blur();
            change(next);
          }}
        />
      )}
      {formulaPath && (
        <FormulaPanel
          key={formulaPath}
          label={textLabel(slide, formulaPath)}
          initial={readText(slide, formulaPath)}
          anchor={findText(formulaPath)}
          onChange={(text) => {
            if (text.trim()) change(writeText(slideRef.current, formulaPath, text));
          }}
          onClose={(text) => closeFormula(formulaPath, text)}
        />
      )}
    </div>
  );
}

interface AnchorBox {
  left: number;
  top: number;
  bottom: number;
  /** Chỗ đặt ngay bên phải đoạn chữ, null khi không đủ rộng. */
  beside: number | null;
}

/** Đo chỗ của một đoạn chữ so với khung slide, đo lại khi slide hoặc cửa sổ đổi kích thước. */
function useAnchorBox(getAnchor: () => HTMLElement | null, dependency: unknown) {
  const boxRef = useRef<HTMLDivElement | null>(null);
  const getAnchorRef = useRef(getAnchor);
  getAnchorRef.current = getAnchor;
  const [box, setBox] = useState<AnchorBox | null>(null);

  useLayoutEffect(() => {
    const parent = boxRef.current?.parentElement;
    if (!parent) return;
    const measure = () => {
      const anchor = getAnchorRef.current();
      if (!anchor) return;
      const frame = parent.getBoundingClientRect();
      const rect = anchor.getBoundingClientRect();
      const width = boxRef.current?.offsetWidth ?? 0;
      const left = Math.max(0, Math.min(rect.left - frame.left, frame.width - width));
      const right = rect.right - frame.left + 12;
      const next: AnchorBox = {
        left,
        top: rect.top - frame.top,
        bottom: rect.bottom - frame.top,
        beside: right + width <= frame.width ? right : null,
      };
      setBox((prev) =>
        prev && (Object.keys(next) as (keyof AnchorBox)[]).every((key) => prev[key] === next[key])
          ? prev
          : next
      );
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(parent);
    return () => observer.disconnect();
  }, [dependency]);

  return { boxRef, box };
}

function LineToolbar({
  slide,
  path,
  findText,
  onAdd,
  onMoveUp,
  onRemove,
}: {
  slide: SlideSpec;
  path: string;
  findText: (path: string) => HTMLElement | null;
  onAdd: () => void;
  onMoveUp: () => void;
  onRemove: () => void;
}) {
  const { boxRef, box } = useAnchorBox(() => findText(path), slide);
  const list = listOf(slide, path);
  if (!list) return null;
  const actions = [
    { label: "Thêm", icon: "M8 3v10M3 8h10", onClick: onAdd, disabled: !list.canAdd },
    ...(list.canMoveUp
      ? [{ label: "Đưa lên", icon: "M8 13V3M4 7l4-4 4 4", onClick: onMoveUp, disabled: false }]
      : []),
    {
      label: "Xóa",
      icon: "M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.6 8.5h5.8l.6-8.5",
      onClick: onRemove,
      disabled: !list.canRemove,
    },
  ];

  return (
    <div
      ref={boxRef}
      role="toolbar"
      aria-label={`Thao tác với ${textLabel(slide, path).toLowerCase()}`}
      // Giữ con trỏ trong ô chữ khi bấm nút.
      onMouseDown={(event) => event.preventDefault()}
      className="absolute z-20 flex gap-0.5 rounded-lg border border-border bg-surface p-0.5 shadow-elevated"
      style={{
        // Đứng cạnh dòng đang gõ để không che dòng khác; dòng dài quá thì nằm phía trên.
        left: box?.beside ?? box?.left ?? 0,
        top: !box ? 0 : box.beside === null ? box.top - 44 : (box.top + box.bottom) / 2 - 18,
        visibility: box ? "visible" : "hidden",
      }}
    >
      {actions.map((action) => (
        <button
          key={action.label}
          type="button"
          aria-label={action.label}
          title={action.label}
          disabled={action.disabled}
          onClick={action.onClick}
          className="flex h-8 w-9 cursor-pointer items-center justify-center rounded-md text-fg-secondary hover:bg-surface-muted hover:text-fg focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-text disabled:cursor-not-allowed disabled:opacity-40"
        >
          <svg className="h-4 w-4" viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <path
              d={action.icon}
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </button>
      ))}
    </div>
  );
}

function FormulaPanel({
  label,
  initial,
  anchor,
  onChange,
  onClose,
}: {
  label: string;
  initial: string;
  anchor: HTMLElement | null;
  onChange: (text: string) => void;
  onClose: (text: string) => void;
}) {
  const [text, setText] = useState(initial);
  const { boxRef, box } = useAnchorBox(() => anchor, text);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const warning = getLatexBraceWarning(text);

  // Ô còn ẩn thì trình duyệt không cho đặt con trỏ, nên chờ đo xong chỗ.
  const shown = box !== null;
  useEffect(() => {
    if (!shown) return;
    inputRef.current?.focus();
    inputRef.current?.select();
  }, [shown]);

  return (
    <div
      ref={boxRef}
      role="group"
      aria-label={`Sửa ${label.toLowerCase()}`}
      className="absolute z-20 w-80 max-w-full rounded-xl border border-border bg-surface p-3 shadow-elevated"
      style={{
        left: box?.left ?? 0,
        top: (box?.bottom ?? 0) + 8,
        visibility: box ? "visible" : "hidden",
      }}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) onClose(text);
      }}
      onKeyDown={(event) => {
        if (event.key !== "Escape" && event.key !== "Enter") return;
        event.preventDefault();
        onClose(text);
        anchor?.focus();
      }}
    >
      <FieldLabel htmlFor="slide-formula">{label} (LaTeX)</FieldLabel>
      <Textarea
        id="slide-formula"
        ref={inputRef}
        rows={2}
        className="font-mono text-xs"
        spellCheck={false}
        value={text}
        aria-invalid={Boolean(warning)}
        aria-describedby={warning ? "slide-formula-warning" : undefined}
        onChange={(event) => {
          setText(event.target.value);
          onChange(event.target.value);
        }}
      />
      {warning && (
        <p id="slide-formula-warning" role="status" className="mt-1.5 text-xs text-warning">
          {warning}
        </p>
      )}
    </div>
  );
}
