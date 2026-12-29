"use client";

/**
 * Sửa chữ ngay trên slide: bấm vào chữ là gõ được. Enter thêm ý mới, Backspace ở đầu dòng nối
 * lên dòng trên. Công thức mở một ô nhập nhỏ bên dưới, slide vẽ lại theo từng phím gõ.
 * Ở chế độ khay (màn hình hẹp), bấm chữ hoặc công thức sẽ mở khay cố định ở đáy màn hình.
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
import { createPortal } from "react-dom";
import {
  SlideTextEditorContext,
  type SlideSpec,
  type SlideTextEditorProps,
  type SlideTextKind,
} from "@lecture/design-system";
import { FormulaFields } from "./FormulaFields";
import { LineTools } from "./LineTools";
import {
  addToList,
  emptyRule,
  joinLineUp,
  listOf,
  moveLineDown,
  moveLineUp,
  readText,
  removeFromList,
  replaceLine,
  textLabel,
  writeText,
} from "./slide-text";
import { BULLET_PREFIX } from "./text-tray";
import { TextTray } from "./TextTray";

/** Chỗ cần đặt con trỏ sau khi slide đổi; "all" là chọn hết chữ để gõ đè. */
export interface TextFocus {
  path: string;
  caret: number | "all";
}

interface TraySession {
  path: string;
  kind: SlideTextKind;
  caret: number | "all";
  focusKey: number;
}

interface EditingApi {
  slide: SlideSpec;
  tray: boolean;
  /** Vị trí đang mở trong khay dưới đáy. */
  trayPath: string | null;
  openTray: (path: string, kind: SlideTextKind) => void;
  /** Vị trí công thức đang mở ô nhập trên máy tính. */
  formulaPath: string | null;
  openFormula: (path: string) => void;
  onFocus: (path: string) => void;
  onBlur: (path: string, host: HTMLElement, relatedTarget: EventTarget | null) => void;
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

/** Phím đang thuộc về bộ gõ (ví dụ đang ghép dấu tiếng Việt). */
function isComposingEvent(event: React.SyntheticEvent): boolean {
  const native = event.nativeEvent as KeyboardEvent | InputEvent;
  return Boolean(native.isComposing || ("keyCode" in native && native.keyCode === 229));
}

function placeCaret(host: HTMLElement, caret: number | "all") {
  host.focus();
  const range = document.createRange();
  if (caret === "all") {
    range.selectNodeContents(host);
  } else {
    let remaining = Math.max(0, caret);
    const walker = document.createTreeWalker(host, NodeFilter.SHOW_TEXT);
    let placed = false;
    let node: Node | null;
    while ((node = walker.nextNode())) {
      const len = node.textContent?.length ?? 0;
      if (remaining <= len) {
        range.setStart(node, remaining);
        range.collapse(true);
        placed = true;
        break;
      }
      remaining -= len;
    }
    if (!placed) {
      range.selectNodeContents(host);
      range.collapse(false);
    }
  }
  const selection = window.getSelection();
  selection?.removeAllRanges();
  selection?.addRange(range);
}

/** Kiểm tra đường dẫn chữ còn tồn tại trên slide (ví dụ sau khi hoàn tác). */
function pathExists(slide: SlideSpec, path: string): boolean {
  if (path.startsWith("elements.")) {
    const parts = path.split(".");
    if (!slide.elements?.[Number(parts[1])]) return false;
    if (parts.length >= 4) {
      const list = listOf(slide, path);
      if (list && list.index >= list.count) return false;
    }
    return true;
  }
  const list = listOf(slide, path);
  if (list && list.index >= list.count) return false;
  return true;
}

function SlideTextField(props: SlideTextEditorProps) {
  return props.kind === "formula" ? <FormulaText {...props} /> : <PlainText {...props} />;
}

function FormulaText({ path, block, children }: SlideTextEditorProps) {
  const api = useContext(EditingContext)!;
  const active = api.tray ? api.trayPath === path : api.formulaPath === path;
  const open = () => (api.tray ? api.openTray(path, "formula") : api.openFormula(path));
  return (
    <span
      role="button"
      tabIndex={0}
      data-slide-text={path}
      data-slide-text-kind="formula"
      aria-label={`Sửa ${textLabel(api.slide, path).toLowerCase()}`}
      aria-expanded={active}
      onClick={open}
      onKeyDown={(event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        open();
      }}
      className={`${MARK} cursor-pointer focus-visible:outline-4 focus-visible:outline-solid ${
        block ? "block" : ""
      } ${active ? "outline-4 outline-solid" : ""}`}
    >
      {children}
    </span>
  );
}

function PlainText({ path, value, kind, children }: SlideTextEditorProps) {
  const api = useContext(EditingContext)!;
  const hostRef = useRef<HTMLSpanElement | null>(null);
  const composingRef = useRef(false);
  const [editing, setEditing] = useState(false);
  // Chữ có công thức hay nhãn mặc định được vẽ khác chữ gốc: bấm vào mới đổi sang chữ gốc.
  const drawn = children !== undefined && children !== value;
  const showHost = !api.tray && (editing || !drawn);
  const label = textLabel(api.slide, path);

  const startRef = useRef(false);
  // React không quản chữ bên trong ô, nhờ vậy bộ gõ tiếng Việt không bị ngắt giữa chừng.
  useLayoutEffect(() => {
    const host = hostRef.current;
    if (!host || composingRef.current || hostText(host) === value) return;
    const focused = document.activeElement === host;
    host.textContent = value;
    if (focused && !startRef.current) placeCaret(host, value.length);
  }, [value, showHost]);

  useLayoutEffect(() => {
    if (!startRef.current || !hostRef.current) return;
    startRef.current = false;
    placeCaret(hostRef.current, value.length);
  });

  if (api.tray) {
    const active = api.trayPath === path;
    const open = () => api.openTray(path, kind);
    return (
      <span
        key="tray"
        role="button"
        tabIndex={0}
        data-slide-text={path}
        data-slide-text-kind={kind}
        data-placeholder={label}
        aria-label={`Sửa ${label.toLowerCase()}`}
        aria-expanded={active}
        onClick={open}
        onKeyDown={(event) => {
          if (event.key !== "Enter" && event.key !== " ") return;
          event.preventDefault();
          open();
        }}
        className={`${TEXT_CLASS} focus-visible:outline-4 focus-visible:outline-solid empty:before:opacity-50 empty:before:content-[attr(data-placeholder)] ${
          active ? "outline-4 outline-solid" : ""
        }`}
      >
        {children ?? value}
      </span>
    );
  }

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
        data-slide-text-kind={kind}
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
    if (isComposingEvent(event)) return;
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
      .map((line) => line.replace(BULLET_PREFIX, "").trim())
      .filter(Boolean);
    if (lines.length < 2) return;
    event.preventDefault();
    const [before, after] = splitAtCaret(event.currentTarget);
    const last = lines.length - 1;
    const next = lines.map(
      (line, index) => (index === 0 ? before : "") + line + (index === last ? after : "")
    );
    if (!api.onLines(path, next, next[last].length - after.length)) {
      const host = event.currentTarget;
      const joined = lines.join(" ");
      const text = before + joined + after;
      host.textContent = text;
      api.onInput(path, text);
      placeCaret(host, before.length + joined.length);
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
      data-slide-text-kind={kind}
      data-placeholder={label}
      onFocus={() => {
        setEditing(true);
        api.onFocus(path);
      }}
      onBlur={(event) => {
        setEditing(false);
        api.onBlur(path, event.currentTarget, event.relatedTarget);
      }}
      onCompositionStart={() => {
        composingRef.current = true;
      }}
      onCompositionEnd={() => {
        composingRef.current = false;
      }}
      onInput={(event) => {
        const host = event.currentTarget;
        const composing = composingRef.current || isComposingEvent(event);
        // Xóa hết chữ thì trình duyệt hay để lại một thẻ xuống dòng, làm mất chữ gợi ý.
        if (!composing && !hostText(host) && host.firstChild) host.textContent = "";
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
  toolsSlot,
  onActiveChange,
  tray = false,
  trayBlocked = false,
  children,
}: {
  slide: SlideSpec;
  onChange: (next: SlideSpec) => void;
  /** Đoạn chữ cần mở ngay, dùng khi vừa thêm từ cột phải. */
  focus: TextFocus | null;
  onFocusHandled: () => void;
  /** Chỗ đặt nhóm nút thao tác dòng phía trên slide. */
  toolsSlot: HTMLElement | null;
  /** Báo đoạn chữ đang gõ hoặc công thức đang mở, null khi không còn. */
  onActiveChange: (path: string | null) => void;
  /** Dùng khay sửa chữ ở đáy màn hình thay vì gõ thẳng trên slide. */
  tray?: boolean;
  /** Đóng khay khi một ngăn kéo khác (như Chỉnh sửa slide) đang mở. */
  trayBlocked?: boolean;
  children: React.ReactNode;
}): React.JSX.Element {
  const rootRef = useRef<HTMLDivElement | null>(null);
  const toolbarRef = useRef<HTMLDivElement | null>(null);
  const slideRef = useRef(slide);
  slideRef.current = slide;
  const onActiveChangeRef = useRef(onActiveChange);
  onActiveChangeRef.current = onActiveChange;
  const pendingRef = useRef<TextFocus | null>(null);
  const [activePath, setActivePath] = useState<string | null>(null);
  const [formulaPath, setFormulaPath] = useState<string | null>(null);
  const [traySession, setTraySession] = useState<TraySession | null>(null);
  const trayDraftRef = useRef("");
  const focusKeyRef = useRef(0);
  const prevTrayRef = useRef(tray);

  const validTraySession =
    tray && traySession && pathExists(slide, traySession.path) ? traySession : null;

  const reportedActive = tray
    ? (validTraySession?.path ?? null)
    : (formulaPath ?? activePath);
  useEffect(() => {
    onActiveChangeRef.current(reportedActive);
  }, [reportedActive]);

  const findText = useCallback(
    (path: string) =>
      rootRef.current?.querySelector<HTMLElement>(`[data-slide-text="${path}"]`) ?? null,
    []
  );

  const kindOfPath = useCallback(
    (path: string): SlideTextKind => {
      const attr = findText(path)?.dataset.slideTextKind;
      if (attr === "formula" || attr === "multiline" || attr === "text") return attr;
      if (path === "formula_latex") return "formula";
      if (path === "code_block") return "multiline";
      return "text";
    },
    [findText]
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

  const change = useCallback(
    (next: SlideSpec, pending: TextFocus | null = null) => {
      pendingRef.current = pending;
      slideRef.current = next;
      onChange(next);
    },
    [onChange]
  );

  /** Đóng khay (hoặc chuyển sang đoạn chữ khác), áp dụng emptyRule và dồn số thứ tự nếu cần. */
  const closeOrSwitchTray = useCallback(
    (nextTarget?: { path: string; kind: SlideTextKind; caret?: number | "all" }) => {
      const currentSession = traySession;
      let nextSlide = slideRef.current;
      let resolvedPath = nextTarget?.path ?? null;

      if (currentSession) {
        if (nextTarget && nextTarget.path === currentSession.path) {
          setTraySession({
            ...currentSession,
            caret: nextTarget.caret ?? readText(nextSlide, currentSession.path).length,
            focusKey: ++focusKeyRef.current,
          });
          return;
        }
        if (pathExists(nextSlide, currentSession.path) && !trayDraftRef.current.trim()) {
          const rule = emptyRule(nextSlide, currentSession.path);
          if (rule === "clear") {
            nextSlide = writeText(nextSlide, currentSession.path, "");
          } else if (rule === "remove") {
            const removed = listOf(nextSlide, currentSession.path);
            if (removed && removed.canRemove && removed.index < removed.count) {
              if (resolvedPath) {
                const nextList = listOf(nextSlide, resolvedPath);
                if (nextList && nextList.path === removed.path && nextList.index > removed.index) {
                  const suffix = resolvedPath.slice(`${nextList.path}.${nextList.index}`.length);
                  resolvedPath = `${nextList.path}.${nextList.index - 1}${suffix}`;
                }
              }
              nextSlide = removeFromList(nextSlide, currentSession.path);
            }
          }
        }
        if (nextSlide !== slideRef.current) {
          change(nextSlide);
        }
      }

      if (nextTarget && resolvedPath) {
        const text = readText(nextSlide, resolvedPath);
        trayDraftRef.current = text;
        setTraySession({
          path: resolvedPath,
          kind: nextTarget.kind,
          caret: nextTarget.caret ?? text.length,
          focusKey: ++focusKeyRef.current,
        });
      } else {
        setTraySession(null);
      }
    },
    [traySession, change]
  );

  const closeOrSwitchRef = useRef(closeOrSwitchTray);
  closeOrSwitchRef.current = closeOrSwitchTray;

  // Đặt con trỏ sau khi các ô đã nhận chữ mới (chế độ máy tính).
  useLayoutEffect(() => {
    if (tray || !pendingRef.current) return;
    const pending = pendingRef.current;
    pendingRef.current = null;
    openText(pending);
  });

  useEffect(() => {
    if (!focus) return;
    if (tray) {
      closeOrSwitchRef.current({
        path: focus.path,
        kind: kindOfPath(focus.path),
        caret: focus.caret,
      });
    } else {
      openText(focus);
    }
    onFocusHandled();
  }, [focus, tray, kindOfPath, openText, onFocusHandled]);

  // Sang slide khác thì đóng ô công thức và khay của slide cũ.
  useEffect(() => {
    setFormulaPath(null);
    setActivePath(null);
    setTraySession(null);
  }, [slide.slide_id]);

  // Dòng đang mở trong khay bị hoàn tác mất thì đóng khay.
  useEffect(() => {
    if (traySession && !pathExists(slide, traySession.path)) {
      setTraySession(null);
    }
  }, [slide, traySession]);

  // Ngăn kéo Chỉnh sửa slide mở thì đóng khay.
  useEffect(() => {
    if (trayBlocked && traySession) {
      closeOrSwitchRef.current();
    }
  }, [trayBlocked, traySession]);

  // Đổi giữa chế độ máy tính và khay (xoay máy) lúc đang gõ không làm mất chữ.
  useEffect(() => {
    if (prevTrayRef.current === tray) return;
    prevTrayRef.current = tray;
    if (tray) {
      if (formulaPath) {
        const text = readText(slideRef.current, formulaPath);
        trayDraftRef.current = text;
        setTraySession({
          path: formulaPath,
          kind: "formula",
          caret: text.length,
          focusKey: ++focusKeyRef.current,
        });
        setFormulaPath(null);
      } else if (activePath) {
        const text = readText(slideRef.current, activePath);
        trayDraftRef.current = text;
        setTraySession({
          path: activePath,
          kind: kindOfPath(activePath),
          caret: text.length,
          focusKey: ++focusKeyRef.current,
        });
        setActivePath(null);
      }
    } else if (traySession) {
      if (traySession.kind === "formula") {
        setFormulaPath(traySession.path);
      } else {
        pendingRef.current = {
          path: traySession.path,
          caret: trayDraftRef.current.length,
        };
      }
      setTraySession(null);
    }
  }, [tray, formulaPath, activePath, traySession, kindOfPath]);

  // Chạm ra ngoài khay và ngoài đoạn chữ khác thì đóng khay, không nuốt cú chạm.
  useEffect(() => {
    if (!validTraySession) return;
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as HTMLElement | null;
      if (!target) return;
      if (target.closest("[data-text-tray]") || target.closest("[data-slide-text]")) return;
      closeOrSwitchRef.current();
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [validTraySession]);

  const scrollTargetIntoView = useCallback(
    (path: string) => {
      if (typeof window === "undefined") return;
      window.requestAnimationFrame(() => {
        const target = findText(path);
        if (!target) return;
        const trayEl = document.querySelector<HTMLElement>("[data-text-tray]");
        const vv = window.visualViewport;
        const visibleTop = (vv?.offsetTop ?? 0) + 16;
        const trayTop = trayEl
          ? trayEl.getBoundingClientRect().top
          : (vv?.height ?? window.innerHeight) * 0.5;
        const rect = target.getBoundingClientRect();
        if (rect.bottom > trayTop - 16 || rect.top < visibleTop) {
          const available = Math.max(0, trayTop - visibleTop);
          const desiredTop = visibleTop + Math.max(0, (available - rect.height) / 2);
          const delta = rect.top - desiredTop;
          if (Math.abs(delta) > 8) {
            window.scrollBy({ top: delta, behavior: "smooth" });
          }
        }
      });
    },
    [findText]
  );

  // Mở khay hoặc chuyển đoạn chữ thì cuộn đoạn chữ vào vùng nhìn thấy phía trên khay.
  useEffect(() => {
    if (!validTraySession) return;
    scrollTargetIntoView(validTraySession.path);
  }, [validTraySession, scrollTargetIntoView]);

  const handleTrayDraftChange = useCallback((text: string) => {
    trayDraftRef.current = text;
  }, []);

  const handleTrayViewportChange = useCallback(() => {
    if (validTraySession) scrollTargetIntoView(validTraySession.path);
  }, [validTraySession, scrollTargetIntoView]);

  const removeEmptyLine = (path: string, before: SlideSpec) => {
    const current = slideRef.current;
    // Dòng này đã bị nút Xóa hay thao tác khác bỏ rồi thì chỗ này đang là dòng khác.
    if (
      current.slide_id !== before.slide_id ||
      listOf(current, path)?.count !== listOf(before, path)?.count ||
      readText(current, path) !== readText(before, path)
    ) {
      return;
    }
    const blurred = findText(path);
    if (blurred && document.activeElement === blurred) return;
    if (blurred?.isContentEditable && hostText(blurred).trim()) return;
    const removed = listOf(current, path);
    if (!removed || !removed.canRemove || removed.index >= removed.count) return;
    // Trả chữ cũ vào ô, vì dòng dồn lên có chữ y hệt thì ô không tự vẽ lại.
    if (blurred?.isContentEditable) blurred.textContent = readText(current, path);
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

  const cleanEmptyOnLeave = (path: string, host: HTMLElement) => {
    const current = slideRef.current;
    if (hostText(host).trim()) return;
    const rule = emptyRule(current, path);
    if (rule === "keep") host.textContent = readText(current, path);
    else if (rule === "clear") change(writeText(current, path, ""));
    else {
      // Chờ con trỏ sang chỗ mới rồi mới bỏ dòng, chỉ gọi onChange một lần.
      setTimeout(() => removeEmptyLine(path, current), 0);
    }
  };

  const applyInput = (path: string, text: string) => {
    const current = slideRef.current;
    // Ô vừa bị xóa hết chữ thường sắp được gõ lại, nên chờ rời ô mới bỏ nó khỏi slide.
    if (!text && (path.startsWith("elements.") || !listOf(current, path))) return;
    change(writeText(current, path, text));
  };

  const api: EditingApi = {
    slide,
    tray,
    trayPath: validTraySession?.path ?? null,
    openTray: (path, kind) => closeOrSwitchTray({ path, kind }),
    formulaPath,
    openFormula: setFormulaPath,
    onFocus: (path) => {
      setFormulaPath(null);
      setActivePath(path);
    },
    onBlur: (path, host, relatedTarget) => {
      const inToolbar =
        relatedTarget instanceof Node && Boolean(toolbarRef.current?.contains(relatedTarget));
      if (inToolbar) return;
      setActivePath((current) => (current === path ? null : current));
      cleanEmptyOnLeave(path, host);
    },
    onInput: applyInput,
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

  // Hoàn tác có thể bỏ mất dòng đang gõ, khi đó thanh nút cũng ẩn theo.
  const activeLine = activePath ? listOf(slide, activePath) : null;
  const trayLine = validTraySession ? listOf(slide, validTraySession.path) : null;

  const closeFormula = (path: string, text: string) => {
    setFormulaPath(null);
    if (!text.trim() && emptyRule(slideRef.current, path) === "clear") {
      change(writeText(slideRef.current, path, ""));
    }
  };

  const addLineFrom = (path: string, inTray: boolean) => {
    const added = addToList(slideRef.current, path);
    if (!added) return;
    if (inTray && validTraySession) {
      const text = readText(added.slide, added.path);
      trayDraftRef.current = text;
      setTraySession({
        path: added.path,
        kind: validTraySession.kind,
        caret: text ? "all" : 0,
        focusKey: ++focusKeyRef.current,
      });
      change(added.slide);
    } else {
      setActivePath(added.path);
      change(added.slide, { path: added.path, caret: "all" });
    }
  };

  const moveLineFrom = (path: string, delta: -1 | 1, inTray: boolean) => {
    const list = listOf(slideRef.current, path);
    if (!list || (delta === -1 ? !list.canMoveUp : !list.canMoveDown)) return;
    const field = path.slice(`${list.path}.${list.index}`.length);
    const nextPath = `${list.path}.${list.index + delta}${field}`;
    const nextSlide =
      delta === -1 ? moveLineUp(slideRef.current, path) : moveLineDown(slideRef.current, path);
    const caret = readText(nextSlide, nextPath).length;
    if (inTray && validTraySession) {
      trayDraftRef.current = readText(nextSlide, nextPath);
      setTraySession({
        path: nextPath,
        kind: validTraySession.kind,
        caret,
        focusKey: ++focusKeyRef.current,
      });
      change(nextSlide);
    } else {
      setActivePath(nextPath);
      change(nextSlide, { path: nextPath, caret });
    }
  };

  const removeLineFrom = (path: string, inTray: boolean) => {
    const next = removeFromList(slideRef.current, path);
    if (inTray) {
      setTraySession(null);
    } else {
      const host = findText(path);
      setActivePath(null);
      host?.blur();
    }
    change(next);
  };

  return (
    <div ref={rootRef} className="relative">
      <SlideTextEditorContext.Provider value={SlideTextField}>
        <EditingContext.Provider value={api}>{children}</EditingContext.Provider>
      </SlideTextEditorContext.Provider>
      {!tray &&
        activeLine &&
        activeLine.index < activeLine.count &&
        activePath &&
        toolsSlot &&
        createPortal(
          <div
            ref={toolbarRef}
            role="toolbar"
            aria-label={`Thao tác với ${textLabel(slide, activePath).toLowerCase()}`}
            // Giữ con trỏ trong ô chữ khi bấm nút.
            onMouseDown={(event) => event.preventDefault()}
            onBlur={(event) => {
              const next = event.relatedTarget;
              if (next instanceof Node) {
                if (toolbarRef.current?.contains(next)) return;
                if (findText(activePath)?.contains(next)) return;
              }
              setActivePath((current) => (current === activePath ? null : current));
              const host = findText(activePath);
              if (host?.isContentEditable) cleanEmptyOnLeave(activePath, host);
            }}
            className="flex flex-wrap items-center gap-2"
          >
            <LineTools
              path={activePath}
              line={activeLine}
              onAdd={() => addLineFrom(activePath, false)}
              onMoveUp={() => moveLineFrom(activePath, -1, false)}
              onMoveDown={() => moveLineFrom(activePath, 1, false)}
              onRemove={() => removeLineFrom(activePath, false)}
            />
          </div>,
          toolsSlot
        )}
      {!tray && formulaPath && (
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
      {validTraySession && (
        <TextTray
          path={validTraySession.path}
          label={textLabel(slide, validTraySession.path)}
          kind={validTraySession.kind}
          value={readText(slide, validTraySession.path)}
          caret={validTraySession.caret}
          focusKey={validTraySession.focusKey}
          line={trayLine}
          onDraftChange={handleTrayDraftChange}
          onInput={(text) => {
            if (validTraySession.kind === "formula") {
              if (text.trim()) change(writeText(slideRef.current, validTraySession.path, text));
            } else {
              applyInput(validTraySession.path, text);
            }
          }}
          onSplit={(lines) => {
            const path = validTraySession.path;
            const next = replaceLine(slideRef.current, path, lines);
            const list = listOf(slideRef.current, path);
            if (!next || !list) return false;
            const target = `${list.path}.${list.index + lines.length - 1}`;
            const targetText = readText(next, target);
            const filled = !lines[lines.length - 1] && Boolean(targetText);
            trayDraftRef.current = targetText;
            setTraySession({
              path: target,
              kind: validTraySession.kind,
              // Bấm Enter thì con trỏ ở đầu dòng mới, dán nhiều dòng thì ở cuối.
              caret: filled ? "all" : lines.length === 2 ? 0 : targetText.length,
              focusKey: ++focusKeyRef.current,
            });
            change(next);
            return true;
          }}
          onJoinUp={(text) => {
            const joined = joinLineUp(slideRef.current, validTraySession.path, text);
            if (!joined) return false;
            trayDraftRef.current = readText(joined.slide, joined.path);
            setTraySession({
              path: joined.path,
              kind: validTraySession.kind,
              caret: joined.caret,
              focusKey: ++focusKeyRef.current,
            });
            change(joined.slide);
            return true;
          }}
          onAddLine={() => addLineFrom(validTraySession.path, true)}
          onMoveUp={() => moveLineFrom(validTraySession.path, -1, true)}
          onMoveDown={() => moveLineFrom(validTraySession.path, 1, true)}
          onRemoveLine={() => removeLineFrom(validTraySession.path, true)}
          onDone={() => closeOrSwitchTray()}
          onViewportChange={handleTrayViewportChange}
        />
      )}
    </div>
  );
}

interface AnchorBox {
  left: number;
  top: number;
  bottom: number;
  /** Vị trí dọc cho khung công thức, tự lật lên trên khi phía dưới thiếu chỗ. */
  formulaTop: number;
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
      const height = boxRef.current?.offsetHeight ?? 0;
      const left = Math.max(0, Math.min(rect.left - frame.left, frame.width - width));
      const top = rect.top - frame.top;
      const bottom = rect.bottom - frame.top;
      const fitsBelow = bottom + 8 + height <= frame.height;
      const fitsAbove = top - 8 - height >= 0;
      const next: AnchorBox = {
        left,
        top,
        bottom,
        formulaTop: !fitsBelow && fitsAbove ? top - 8 - height : bottom + 8,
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
      className="absolute z-20 w-88 max-w-full rounded-xl border border-border bg-surface p-3 shadow-elevated"
      style={{
        left: box?.left ?? 0,
        top: box?.formulaTop ?? 0,
        visibility: box ? "visible" : "hidden",
      }}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) onClose(text);
      }}
      onKeyDown={(event) => {
        if (isComposingEvent(event)) return;
        if (event.key === "Escape" || (event.key === "Enter" && event.target === inputRef.current)) {
          event.preventDefault();
          onClose(text);
          anchor?.focus();
        }
      }}
    >
      <FormulaFields
        label={label}
        value={text}
        inputRef={inputRef}
        onChange={(next) => {
          setText(next);
          onChange(next);
        }}
      />
    </div>
  );
}
