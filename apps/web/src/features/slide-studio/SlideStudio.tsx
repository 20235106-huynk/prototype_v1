"use client";

/** Xem trước và sửa từng slide. Lưu không tốn credit và không tạo lại video. */
import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  blockModule,
  fitSlide,
  isBuiltinElementType,
  ResponsiveSlideViewport,
  resolveSlideTheme,
  SLIDE_LAYOUT_META,
  type Figure,
  type LectureEstimate,
  type SlideCanvasProps,
  type SlideDeckSpec,
  type SlideElementType,
  type SlideLayout,
  type SlideSpec,
} from "@lecture/design-system";
import { renderFormulaHtml } from "@/lib/formula";
import { ActionMenu, type ActionMenuItem, Button, EditorColumns, Toast } from "@/ui";
import {
  addSlide,
  duplicateSlide,
  isNewSlide,
  moveSlide,
  moveSlideTo,
  removeSlide,
  type DeckActionResult,
} from "./deck-actions";
import { HIDDEN_ELEMENT_LAYOUTS, MAX_SLIDE_ELEMENTS, newElement } from "./element-form";
import { ElementLibraryModal } from "./ElementLibraryModal";
import { ElementPanel } from "./ElementPanel";
import { ElementPicker } from "./ElementPicker";
import { emptyFrames, withHint } from "./image-requests";
import { ImageBatchDialog } from "./ImageBatchDialog";
import {
  ADDABLE_PART_LABELS,
  getAddableParts,
  getHiddenParts,
  type AddablePart,
} from "./inspector";
import { InspectorDrawer } from "./InspectorDrawer";
import { canRevertLayout, switchSlideLayout, type LayoutChange } from "./layout-switch";
import { LayoutMenu } from "./LayoutMenu";
import { resolveSlideBanner, type SlideBannerKind } from "./slide-banner";
import { SlideBanner } from "./SlideBanner";
import { SlideFields } from "./SlideFields";
import { SlideImageBox } from "./SlideImageBox";
import { SlideNotes } from "./SlideNotes";
import { resolveTarget, targetOfText, type SlideTarget } from "./slide-target";
import { addPart } from "./slide-text";
import { SlideTextEditing, type TextFocus } from "./SlideTextEditing";
import { SlideThumbnails } from "./SlideThumbnails";

export function SlideStudio({
  lectureId,
  subjectPack,
  suggestedElements = [],
  packs,
  deck,
  initialSlideId = null,
  onInitialSlideHandled,
  onOpenOutline,
  onDeckChange,
  canUndo,
  onUndo,
  renderImage,
  showCitations,
  estimate,
  dirty,
  saving,
  saveError,
  actionError,
  hasConflict,
  slidesOutdated,
  missingOutputs,
  busy,
  downloadBusy = false,
  creatingImages,
  locked,
  isSlideLocked,
  aiBusy,
  hasPreviousDeck,
  warnAiFigure = false,
  onSave,
  onKeepMine,
  onDiscardConflicted,
  onReload,
  onRestore,
  onRestoreSlide,
  onDownload,
  onRewrite,
  onCreateImages,
  onCreateLibraryImage,
  onAttachImage,
  onAttachLibraryImage,
  onRemoveImage,
  onUpdateFigure,
}: {
  lectureId: string;
  subjectPack: string;
  suggestedElements?: readonly string[];
  packs: readonly { id: string; name: string }[];
  deck: SlideDeckSpec;
  initialSlideId?: string | null;
  onInitialSlideHandled?: () => void;
  onOpenOutline: () => void;
  onDeckChange: (next: SlideDeckSpec) => void;
  canUndo: boolean;
  onUndo: () => void;
  renderImage?: SlideCanvasProps["renderImage"];
  showCitations: boolean;
  estimate: LectureEstimate | null;
  dirty: boolean;
  saving: boolean;
  saveError: string | null;
  actionError: string | null;
  hasConflict: boolean;
  slidesOutdated: boolean;
  missingOutputs: readonly string[];
  busy: boolean;
  downloadBusy?: boolean;
  creatingImages: boolean;
  /** AI đang ghi lại toàn bộ slide nên khóa cả bộ. */
  locked: boolean;
  /** Khóa riêng từng slide đang chạy slide_rewrite hoặc image. */
  isSlideLocked: (slideId: string) => boolean;
  aiBusy: boolean;
  hasPreviousDeck: boolean;
  warnAiFigure?: boolean;
  onSave: () => void;
  onKeepMine: () => void;
  onDiscardConflicted: () => void;
  onReload: () => void;
  onRestore: () => void;
  onRestoreSlide: (slideId: string) => void;
  onDownload: () => void;
  onRewrite: (slideId: string) => void;
  onCreateImages: (slideIds: string[]) => void;
  onCreateLibraryImage: (
    slideId: string,
    imagePrompt: string | null,
    kind: "scene" | "sticker"
  ) => Promise<void>;
  onAttachImage: (slideId: string, file: File) => void;
  onAttachLibraryImage: (slideId: string, elementId: string) => Promise<void>;
  onRemoveImage: (slideId: string) => void;
  onUpdateFigure: (slideId: string, figure: Figure) => Promise<void>;
}) {
  const slides = deck.slides;
  const [libraryOpen, setLibraryOpen] = useState(false);
  const [batchDialogOpen, setBatchDialogOpen] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [requestedTarget, setRequestedTarget] = useState<SlideTarget>({ kind: "slide" });
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [textFocus, setTextFocus] = useState<TextFocus | null>(null);
  const [toolsSlot, setToolsSlot] = useState<HTMLDivElement | null>(null);
  const [lastLayoutChange, setLastLayoutChange] = useState<LayoutChange | null>(null);
  const [deletedToast, setDeletedToast] = useState<{
    slideId: string;
    elementsJson: string;
  } | null>(null);
  const [dismissedOutdated, setDismissedOutdated] = useState(false);
  const [dismissedMissingKey, setDismissedMissingKey] = useState<string | null>(null);
  const [dismissedError, setDismissedError] = useState<string | null>(null);
  const [dismissedHiddenKey, setDismissedHiddenKey] = useState<string | null>(null);
  /** Tăng lên mỗi lần cần mở cột phải. */
  const [settingsRequest, setSettingsRequest] = useState(0);
  /** Tăng lên mỗi lần bấm "Xem nguồn" trên thông báo. */
  const [sourcesOpenRequest, setSourcesOpenRequest] = useState(0);
  const [isNarrow, setIsNarrow] = useState(false);
  const [activeTextPath, setActiveTextPath] = useState<string | null>(null);
  const clearTextFocus = useCallback(() => setTextFocus(null), []);
  const handleActiveTextChange = useCallback((path: string | null) => {
    setActiveTextPath(path);
    if (path !== null) setRequestedTarget(targetOfText(path));
  }, []);
  const drawerTriggerRef = useRef<HTMLButtonElement | null>(null);
  const previewRef = useRef<HTMLDivElement | null>(null);
  const onInitialSlideHandledRef = useRef(onInitialSlideHandled);
  onInitialSlideHandledRef.current = onInitialSlideHandled;
  // Nhớ cả slide_id và vị trí để không nhảy slide khi nơi khác thêm/xóa phía trước.
  const [selection, setSelection] = useState<{ id: string | null; idx: number }>(() => {
    const initialIdx =
      initialSlideId !== null ? slides.findIndex((s) => s.slide_id === initialSlideId) : -1;
    if (initialIdx !== -1) {
      return { id: slides[initialIdx].slide_id, idx: initialIdx };
    }
    return {
      id: slides[0]?.slide_id ?? null,
      idx: 0,
    };
  });

  // Thao tác sau chạy lại thì lỗi cũ được xóa, nên lỗi mới y hệt vẫn hiện.
  useEffect(() => {
    if (!actionError) setDismissedError(null);
  }, [actionError]);

  useEffect(() => {
    const mq = window.matchMedia("(max-width: 1023px)");
    setIsNarrow(mq.matches);
    const onChange = (event: MediaQueryListEvent) => setIsNarrow(event.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    if (!initialSlideId) return;
    const targetIdx = slides.findIndex((s) => s.slide_id === initialSlideId);
    if (targetIdx !== -1) {
      setSelection({ id: initialSlideId, idx: targetIdx });
      onInitialSlideHandledRef.current?.();
    }
  }, [initialSlideId, slides]);

  const foundIdx =
    selection.id !== null ? slides.findIndex((s) => s.slide_id === selection.id) : -1;
  const safeIdx =
    foundIdx !== -1
      ? foundIdx
      : Math.min(Math.max(selection.idx, 0), Math.max(slides.length - 1, 0));
  const slide = slides[safeIdx];
  const slideId = slide?.slide_id ?? null;
  const target: SlideTarget = slide ? resolveTarget(slide, requestedTarget) : { kind: "slide" };

  // Sang slide khác thì quay về phần chung.
  useEffect(() => {
    setRequestedTarget({ kind: "slide" });
    setSourcesOpenRequest(0);
    setActiveTextPath(null);
  }, [slideId]);

  useEffect(() => {
    if (requestedTarget.kind === "element" && target.kind === "slide") {
      setRequestedTarget({ kind: "slide" });
    }
  }, [requestedTarget, target]);

  useEffect(() => {
    if (!slide) return;
    if (selection.id !== slide.slide_id || selection.idx !== safeIdx) {
      // Vừa có yêu cầu mở slide khác (hoàn tác, sang từ Lời đọc) thì không ghi đè yêu cầu đó.
      setSelection((prev) =>
        prev === selection ? { id: slide.slide_id, idx: safeIdx } : prev
      );
    }
  }, [slide, selection, safeIdx]);

  // Đặt dấu đang chọn lên khối và hình sau mỗi lần vẽ, vì nội dung slide do design-system vẽ.
  useLayoutEffect(() => {
    const root = previewRef.current;
    if (!root) return;
    root.querySelectorAll<HTMLElement>("[data-slide-element]").forEach((el) => {
      const selected =
        target.kind === "element" && el.dataset.slideElement === String(target.index);
      if (selected) el.dataset.selected = "";
      else delete el.dataset.selected;
    });
    root.querySelectorAll<HTMLElement>("[data-slide-image]").forEach((el) => {
      if (target.kind === "image") el.dataset.selected = "";
      else delete el.dataset.selected;
    });
  });

  // Phím Escape khi không gõ thì bỏ chọn hình/khối về phần chung.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || event.defaultPrevented || event.isComposing) return;
      if (libraryOpen || batchDialogOpen || pickerOpen || drawerOpen) return;
      const active = document.activeElement;
      if (active instanceof HTMLElement) {
        const tag = active.tagName;
        if (
          tag === "INPUT" ||
          tag === "TEXTAREA" ||
          tag === "SELECT" ||
          active.isContentEditable
        ) {
          return;
        }
      }
      setRequestedTarget((current) => (current.kind === "slide" ? current : { kind: "slide" }));
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [libraryOpen, batchDialogOpen, pickerOpen, drawerOpen]);

  // Ẩn Toast hoàn tác xóa khối nếu slide đổi sang slide khác hoặc danh sách khối thay đổi.
  const currentElementsJson = slide ? JSON.stringify(slide.elements ?? []) : "";
  const showDeletedToast =
    deletedToast !== null &&
    slide !== undefined &&
    deletedToast.slideId === slide.slide_id &&
    deletedToast.elementsJson === currentElementsJson;

  useEffect(() => {
    if (deletedToast && !showDeletedToast) {
      setDeletedToast(null);
    }
  }, [deletedToast, showDeletedToast]);

  if (!slide) return null;
  const currentLocked = isSlideLocked(slide.slide_id);
  const trayOpen = isNarrow && !currentLocked && activeTextPath !== null;
  const isUnsavedNew = isNewSlide(slide.slide_id);
  // Chưa tải xong estimate thì vẫn hiện, để ô đang gõ không biến mất.
  const aiImages = estimate?.image_generation_enabled !== false;
  const atMaxSlides =
    estimate !== null && slides.length >= estimate.max_deck_slides;
  const needsReviewUnchecked =
    slide.grounding_status === "needs_review" && !slide.teacher_reviewed;
  const hiddenParts = getHiddenParts(slide);
  const hasInspectorAttention = hiddenParts.length > 0 || needsReviewUnchecked;
  const canRevert = canRevertLayout(slide, lastLayoutChange);
  // Xét cả bản chiếu lẫn bản video có phụ đề. Khung chờ hình chỉ hiện khi soạn nên không tính.
  const tooDense = [false, true].some(
    (reserveSubtitleSpace) =>
      fitSlide(slide, {
        deckTitle: deck.deck_title,
        showCitations,
        showImagePlaceholder: false,
        reserveSubtitleSpace,
      }).tooDense
  );

  const missingKey = missingOutputs.join("\0");
  const hiddenKey = `${slide.slide_id}:${hiddenParts.join(",")}`;
  const dismissed = new Set<SlideBannerKind>();
  if (dismissedOutdated) dismissed.add("slides_outdated");
  if (dismissedMissingKey !== null && dismissedMissingKey === missingKey) {
    dismissed.add("missing_outputs");
  }
  if (actionError !== null && dismissedError === actionError) dismissed.add("action_error");
  if (dismissedHiddenKey !== null && dismissedHiddenKey === hiddenKey) {
    dismissed.add("hidden_parts");
  }
  const banner = resolveSlideBanner({
    hasConflict,
    saveError,
    actionError,
    deckLocked: locked,
    slideLocked: currentLocked,
    hiddenParts: hiddenParts.length > 0,
    needsReview: needsReviewUnchecked,
    tooDense,
    slidesOutdated,
    missingOutputs,
    dismissed,
  });

  function dismissBanner() {
    if (banner?.kind === "action_error") setDismissedError(actionError);
    else if (banner?.kind === "hidden_parts") setDismissedHiddenKey(hiddenKey);
    else if (banner?.kind === "slides_outdated") setDismissedOutdated(true);
    else if (banner?.kind === "missing_outputs") setDismissedMissingKey(missingKey);
  }

  function confirmReload() {
    if (!dirty || window.confirm("Tải bản mới có thể làm mất chỗ bạn chưa lưu. Tiếp tục?")) {
      onReload();
    }
  }

  function confirmRestore() {
    if (window.confirm("Khôi phục bộ slide trước sẽ thay bộ slide hiện tại. Tiếp tục?")) {
      onRestore();
    }
  }

  function confirmRewrite() {
    const costText = estimate ? `Tốn ${estimate.slide_rewrite_cost} credit. ` : "";
    if (
      window.confirm(
        `AI sẽ soạn lại slide này. ${costText}Bản đang có được cất lại để khôi phục. Tiếp tục?`
      )
    ) {
      onRewrite(slide.slide_id);
    }
  }

  function confirmRemoveImage() {
    if (window.confirm("Gỡ hình khỏi slide này? Hoàn tác không lấy lại được hình.")) {
      onRemoveImage(slide.slide_id);
    }
  }

  function changeDeck(next: SlideDeckSpec) {
    setDeletedToast(null);
    onDeckChange(next);
  }

  function updateSlide(patch: Partial<SlideSpec>) {
    changeDeck({
      ...deck,
      slides: slides.map((s, idx) => (idx === safeIdx ? { ...s, ...patch } : s)),
    });
  }

  /** Thêm một phần chữ rồi đặt con trỏ ngay trên slide để gõ. */
  function handleAddPart(part: AddablePart) {
    const added = addPart(slide, part);
    if (!added) return;
    updateSlide(added.slide);
    setDrawerOpen(false);
    setTextFocus({ path: added.path, caret: "all" });
  }

  function openInspectorTarget(next: SlideTarget) {
    setRequestedTarget(next);
    if (window.matchMedia("(max-width: 1023px)").matches) setDrawerOpen(true);
    else setSettingsRequest((count) => count + 1);
  }

  function handleSwitchLayout(layout: SlideLayout) {
    if (layout === slide.layout) return;
    const change = switchSlideLayout(slide, layout);
    setLastLayoutChange(change);
    updateSlide(change.after);
  }

  function handleRevertLayout() {
    if (!lastLayoutChange || !canRevert) return;
    updateSlide(lastLayoutChange.before);
    setLastLayoutChange(null);
  }

  function handleAddElement(type: SlideElementType) {
    const created = isBuiltinElementType(type)
      ? newElement(type)
      : blockModule(type)?.create();
    if (!created) return;
    const nextElements = [...(slide.elements ?? []), created];
    updateSlide({ elements: nextElements });
    setPickerOpen(false);
    openInspectorTarget({ kind: "element", index: nextElements.length - 1 });
  }

  function handleRemoveElement(index: number) {
    const nextElements = (slide.elements ?? []).filter((_, i) => i !== index);
    setRequestedTarget({ kind: "slide" });
    setDeletedToast({
      slideId: slide.slide_id,
      elementsJson: JSON.stringify(nextElements),
    });
    onDeckChange({
      ...deck,
      slides: slides.map((s, idx) => (idx === safeIdx ? { ...s, elements: nextElements } : s)),
    });
  }

  function applyDeckAction(result: DeckActionResult) {
    changeDeck(result.deck);
    setSelection({
      id: result.deck.slides[result.index]?.slide_id ?? null,
      idx: result.index,
    });
  }

  function confirmRemoveSlide() {
    if (window.confirm("Xóa slide này?")) {
      applyDeckAction(removeSlide(deck, safeIdx));
    }
  }

  const addBlockedReason = locked
    ? "Hệ thống đang soạn cả bài."
    : atMaxSlides && estimate
      ? `Bài đã đủ ${estimate.max_deck_slides} slide.`
      : null;

  const slideActions: ActionMenuItem[] = [
    {
      label: "AI soạn lại",
      hint: estimate ? `${estimate.slide_rewrite_cost} credit` : undefined,
      disabled: currentLocked || aiBusy || busy || isUnsavedNew,
      onSelect: confirmRewrite,
    },
    {
      label: "Nhân bản",
      hint: atMaxSlides
        ? "Bài đã đủ số slide."
        : needsReviewUnchecked
          ? "Bấm Tôi đã kiểm tra ở mục Nguồn trước đã."
          : "Bản sao không kèm hình.",
      disabled: locked || atMaxSlides || needsReviewUnchecked,
      onSelect: () => applyDeckAction(duplicateSlide(deck, safeIdx)),
    },
    {
      label: "Đưa lên trước",
      disabled: locked || safeIdx === 0,
      onSelect: () => applyDeckAction(moveSlide(deck, safeIdx, -1)),
    },
    {
      label: "Đưa xuống sau",
      disabled: locked || safeIdx === slides.length - 1,
      onSelect: () => applyDeckAction(moveSlide(deck, safeIdx, 1)),
    },
    ...(slide.previous_slide
      ? [
          {
            label: "Khôi phục bản trước của slide",
            disabled: busy || currentLocked,
            onSelect: () => onRestoreSlide(slide.slide_id),
          },
        ]
      : []),
    {
      label: "Xóa slide",
      danger: true,
      disabled: locked || slides.length <= 1 || currentLocked,
      onSelect: confirmRemoveSlide,
    },
  ];

  const elementsHidden = HIDDEN_ELEMENT_LAYOUTS.has(slide.layout);
  const atMaxElements = (slide.elements?.length ?? 0) >= MAX_SLIDE_ELEMENTS;
  const addMenuItems: ActionMenuItem[] = [
    ...getAddableParts(slide).map((part) => ({
      label: ADDABLE_PART_LABELS[part],
      disabled: currentLocked,
      onSelect: () => handleAddPart(part),
    })),
    {
      label: "Hình ảnh",
      disabled: currentLocked,
      onSelect: () => openInspectorTarget({ kind: "image" }),
    },
    ...(!elementsHidden
      ? [
          {
            label: "Khối chuyên môn",
            hint: atMaxElements ? `Đã đủ ${MAX_SLIDE_ELEMENTS} khối.` : undefined,
            disabled: currentLocked || atMaxElements,
            onSelect: () => setPickerOpen(true),
          },
        ]
      : []),
  ];

  const canBatchImages = aiImages && emptyFrames(slides, isSlideLocked).length >= 2;
  const moreMenuItems: ActionMenuItem[] = [
    { label: "Xem dàn ý", onSelect: onOpenOutline },
    ...(canBatchImages
      ? [
          {
            label: "Tạo hình cho nhiều slide",
            disabled: locked || busy || aiBusy,
            onSelect: () => setBatchDialogOpen(true),
          },
        ]
      : []),
    ...(isNarrow
      ? [
          {
            label: "Tải PowerPoint",
            disabled: busy || downloadBusy,
            onSelect: onDownload,
          },
        ]
      : []),
    {
      label: "Tải bản mới",
      hint: "Lấy lại bản đang lưu trên máy chủ.",
      onSelect: confirmReload,
    },
    ...(hasPreviousDeck
      ? [
          {
            label: "Khôi phục bộ slide trước",
            hint: "Thay toàn bộ slide hiện tại.",
            disabled: locked,
            onSelect: confirmRestore,
          },
        ]
      : []),
  ];

  const preview = (
    <div
      ref={previewRef}
      className={[
        "[&_[data-slide-image]]:cursor-pointer [&_[data-slide-image]]:rounded-[6px] [&_[data-slide-image]]:outline-[#0ea5e9] [&_[data-slide-image]]:outline-offset-[6px]",
        "[&_[data-slide-image]:not([data-selected]):hover]:outline-3 [&_[data-slide-image]:not([data-selected]):hover]:outline-dashed",
        "[&_[data-slide-image][data-selected]]:outline-4 [&_[data-slide-image][data-selected]]:outline-solid",
        "[&_[data-slide-element]>*]:cursor-pointer [&_[data-slide-element]>*]:rounded-[6px] [&_[data-slide-element]>*]:outline-[#0ea5e9] [&_[data-slide-element]>*]:outline-offset-[6px]",
        "[&_[data-slide-element]:not([data-selected])>*:hover]:outline-3 [&_[data-slide-element]:not([data-selected])>*:hover]:outline-dashed",
        "[&_[data-slide-element][data-selected]>*]:outline-4 [&_[data-slide-element][data-selected]>*]:outline-solid",
      ].join(" ")}
      onClick={(event) => {
        const node = event.target as HTMLElement;
        if (node.closest("[data-slide-image]")) {
          openInspectorTarget({ kind: "image" });
          return;
        }
        const elementHost = node.closest<HTMLElement>("[data-slide-element]");
        if (elementHost) {
          const index = Number(elementHost.dataset.slideElement);
          if (Number.isInteger(index)) {
            setRequestedTarget({ kind: "element", index });
          }
          return;
        }
        if (node.closest("[data-slide-text]")) return;
        setRequestedTarget({ kind: "slide" });
      }}
    >
      <ResponsiveSlideViewport
        slide={slide}
        deck={deck}
        totalSlides={slides.length}
        showCitations={showCitations}
        showImagePlaceholder
        renderImage={renderImage}
        renderFormulaHtml={renderFormulaHtml}
        className="border border-border shadow-elevated"
      />
    </div>
  );

  return (
    <>
      <EditorColumns
        fit
        settingsRequest={settingsRequest}
        list={
          <SlideThumbnails
            slides={slides}
            deck={deck}
            selectedIndex={safeIdx}
            locked={locked}
            isSlideLocked={isSlideLocked}
            showCitations={showCitations}
            renderImage={renderImage}
            renderFormulaHtml={renderFormulaHtml}
            onSelect={(id, idx) => setSelection({ id, idx })}
            onMoveTo={(from, to) => applyDeckAction(moveSlideTo(deck, from, to))}
            actions={slideActions}
            onAdd={() => applyDeckAction(addSlide(deck, safeIdx))}
            addBlockedReason={addBlockedReason}
          />
        }
        settings={
          <InspectorDrawer
            open={drawerOpen}
            title="Chỉnh sửa slide"
            triggerRef={drawerTriggerRef}
            escapeDisabled={libraryOpen || pickerOpen}
            onClose={() => setDrawerOpen(false)}
          >
            <div className="min-w-0 space-y-3.5">
              {target.kind !== "slide" && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setRequestedTarget({ kind: "slide" })}
                  className="-ml-2"
                >
                  <svg
                    className="h-3.5 w-3.5 shrink-0"
                    viewBox="0 0 16 16"
                    fill="none"
                    aria-hidden="true"
                  >
                    <path
                      d="M10 3.5 5.5 8 10 12.5"
                      stroke="currentColor"
                      strokeWidth="1.5"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                  Về phần chung của slide
                </Button>
              )}

              {currentLocked && !locked && (
                <p className="text-xs text-fg-muted">
                  AI đang xử lý slide này.
                </p>
              )}

              <fieldset disabled={currentLocked} className="min-w-0 space-y-3.5">
                {target.kind === "slide" && (
                  <SlideFields
                    lectureId={lectureId}
                    slide={slide}
                    themeName={deck.theme.name}
                    themeDisabled={locked}
                    sourcesOpenRequest={sourcesOpenRequest}
                    onChange={updateSlide}
                    onThemeChange={(name) =>
                      changeDeck({ ...deck, theme: resolveSlideTheme(name) })
                    }
                    onSelectTarget={setRequestedTarget}
                  />
                )}

                {target.kind === "image" && (
                  <>
                    <h3 className="text-sm font-semibold text-fg">Hình ảnh</h3>
                    <SlideImageBox
                      slide={slide}
                      costPerImage={estimate?.image_cost_per_slide ?? null}
                      aiImages={aiImages}
                      disabled={busy || currentLocked || isUnsavedNew}
                      hintDisabled={currentLocked}
                      aiDisabled={aiBusy || isUnsavedNew}
                      creating={creatingImages}
                      unsavedNew={isUnsavedNew}
                      warnAiFigure={warnAiFigure}
                      onHintChange={(text) =>
                        changeDeck({
                          ...deck,
                          slides: slides.map((s, idx) =>
                            idx === safeIdx ? withHint(s, text) : s
                          ),
                        })
                      }
                      onCreate={() => onCreateImages([slide.slide_id])}
                      onOpenLibrary={() => setLibraryOpen(true)}
                      onAttach={(file) => onAttachImage(slide.slide_id, file)}
                      onRemove={confirmRemoveImage}
                      onUpdateFigure={(figure) => onUpdateFigure(slide.slide_id, figure)}
                    />
                  </>
                )}

                {target.kind === "element" && (
                  <ElementPanel
                    elements={slide.elements ?? []}
                    index={target.index}
                    onChange={(nextElement) =>
                      updateSlide({
                        elements: (slide.elements ?? []).map((el, i) =>
                          i === target.index ? nextElement : el
                        ),
                      })
                    }
                    onRemove={() => handleRemoveElement(target.index)}
                  />
                )}
              </fieldset>
            </div>
          </InspectorDrawer>
        }
      >
        <SlideBanner
          banner={banner}
          saveError={saveError}
          actionError={actionError}
          hiddenParts={hiddenParts}
          canRevertLayout={canRevert}
          missingOutputs={missingOutputs}
          deckLocked={locked}
          currentLocked={currentLocked}
          onKeepMine={onKeepMine}
          onDiscardConflicted={onDiscardConflicted}
          onSave={onSave}
          onRevertLayout={handleRevertLayout}
          onOpenHiddenParts={() => openInspectorTarget({ kind: "slide" })}
          onOpenSources={() => {
            setSourcesOpenRequest((count) => count + 1);
            openInspectorTarget({ kind: "slide" });
          }}
          onMarkReviewed={() => updateSlide({ teacher_reviewed: true })}
          onOpenOutline={onOpenOutline}
          onDismiss={dismissBanner}
        />

        <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 max-lg:justify-end">
          <div
            role="group"
            aria-label="Công cụ sửa slide"
            className={`group flex min-h-8 flex-wrap items-center gap-2 max-lg:fixed max-lg:inset-x-0 max-lg:bottom-0 max-lg:z-20 max-lg:border-t max-lg:border-border max-lg:bg-surface max-lg:px-3 max-lg:pt-2 max-lg:pb-[max(0.5rem,env(safe-area-inset-bottom))] ${
              trayOpen ? "max-lg:hidden" : ""
            }`}
          >
            <div className="flex flex-wrap items-center gap-2 group-has-[[role=toolbar]]:hidden max-lg:grid max-lg:w-full max-lg:grid-cols-3 max-lg:gap-2 max-lg:[&_button]:min-h-11 max-lg:[&_button]:w-full">
              <ActionMenu label="Thêm" items={addMenuItems} />
              <LayoutMenu
                value={slide.layout}
                disabled={currentLocked}
                onSelect={handleSwitchLayout}
              />
              <ActionMenu label="Khác" align="right" items={moreMenuItems} />
            </div>
            <div ref={setToolsSlot} className="contents" />
          </div>
          <div className="flex items-center gap-2">
            <span
              role="status"
              className={`text-xs ${saveError ? "text-danger" : "text-fg-muted"}`}
            >
              {saving
                ? "Đang lưu…"
                : saveError
                  ? "Chưa lưu được"
                  : dirty
                    ? "Chờ lưu…"
                    : "Đã lưu"}
            </span>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={!canUndo}
              aria-label="Hoàn tác"
              title="Hoàn tác (Ctrl+Z)"
              // Giữ con trỏ trong ô chữ đang gõ.
              onMouseDown={(event) => event.preventDefault()}
              onClick={onUndo}
            >
              <svg
                className="h-4 w-4 shrink-0"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M9 14 4 9l5-5" />
                <path d="M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5a5.5 5.5 0 0 1-5.5 5.5H11" />
              </svg>
              <span className="lg:hidden xl:inline">Hoàn tác</span>
            </Button>
            {/* Màn hình hẹp: tải PowerPoint nằm trong menu Khác. */}
            <span className="hidden lg:inline-flex">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                loading={downloadBusy}
                aria-label="Tải PowerPoint"
                title="Công thức và hình khoa học trong file là ảnh. Phần sửa trong PowerPoint không quay về web."
                onClick={onDownload}
              >
                {!downloadBusy && (
                  <svg
                    className="h-4 w-4 shrink-0"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                    <polyline points="7 10 12 15 17 10" />
                    <line x1="12" x2="12" y1="15" y2="3" />
                  </svg>
                )}
                <span className="hidden xl:inline">Tải PowerPoint</span>
              </Button>
            </span>
          </div>
        </div>

        {/* Từ lg, vùng chứa đo kích thước theo chỗ trống còn lại để khung slide vừa khít. */}
        <div className="w-full lg:flex lg:min-h-[14rem] lg:flex-1 lg:items-center lg:justify-center lg:[container-type:size]">
          <div
            data-slide-preview
            className="mx-auto w-full lg:w-[min(100cqw,calc(100cqh*16/9))]"
          >
            {currentLocked ? (
              preview
            ) : (
              <SlideTextEditing
                slide={slide}
                onChange={updateSlide}
                focus={textFocus}
                onFocusHandled={clearTextFocus}
                toolsSlot={isNarrow ? null : toolsSlot}
                onActiveChange={handleActiveTextChange}
                tray={isNarrow}
                trayBlocked={drawerOpen}
              >
                {preview}
              </SlideTextEditing>
            )}
          </div>
        </div>

        <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 lg:hidden">
          <p className="text-xs text-fg-muted">{SLIDE_LAYOUT_META[slide.layout]?.label}</p>
          <Button
            ref={drawerTriggerRef}
            type="button"
            size="sm"
            variant="secondary"
            onClick={() => setDrawerOpen(true)}
          >
            Chỉnh sửa slide
            {hasInspectorAttention && (
              <span
                className="inline-block h-2 w-2 rounded-full bg-warning"
                aria-hidden="true"
              />
            )}
          </Button>
        </div>

        <div className="max-lg:pb-[calc(4.25rem+env(safe-area-inset-bottom))]">
          <SlideNotes
            value={slide.speaker_notes ?? ""}
            disabled={currentLocked}
            onChange={(speaker_notes) => updateSlide({ speaker_notes })}
          />
        </div>
      </EditorColumns>

      <ElementPicker
        open={pickerOpen}
        subjectPack={subjectPack}
        suggested={suggestedElements}
        onPick={handleAddElement}
        onClose={() => setPickerOpen(false)}
      />

      <ImageBatchDialog
        open={batchDialogOpen}
        onClose={() => setBatchDialogOpen(false)}
        slides={slides}
        isSlideLocked={isSlideLocked}
        costPerImage={estimate?.image_cost_per_slide ?? null}
        disabled={locked || busy}
        aiDisabled={aiBusy}
        creating={creatingImages}
        warnAiFigure={warnAiFigure}
        onCreate={(slideIds) => {
          setBatchDialogOpen(false);
          onCreateImages(slideIds);
        }}
      />

      <ElementLibraryModal
        open={libraryOpen}
        slide={slide}
        currentSubjectPack={subjectPack}
        packs={packs}
        aiImages={aiImages}
        aiDisabled={busy || currentLocked || aiBusy || isUnsavedNew}
        costPerImage={estimate?.image_cost_per_slide ?? null}
        onSelect={async (elementId) => {
          await onAttachLibraryImage(slide.slide_id, elementId);
          setLibraryOpen(false);
        }}
        onCreateAi={async (imagePrompt, kind) => {
          await onCreateLibraryImage(slide.slide_id, imagePrompt, kind);
          setLibraryOpen(false);
        }}
        onClose={() => setLibraryOpen(false)}
      />

      {showDeletedToast && (
        <Toast
          message="Đã xóa khối"
          actionLabel="Hoàn tác"
          onAction={() => {
            setDeletedToast(null);
            onUndo();
          }}
          onClose={() => setDeletedToast(null)}
        />
      )}
    </>
  );
}
