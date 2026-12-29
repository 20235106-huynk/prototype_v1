"use client";

/** Xem trước và sửa từng slide. Lưu không tốn credit và không tạo lại video. */
import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  fitSlide,
  ResponsiveSlideViewport,
  resolveSlideTheme,
  SLIDE_LAYOUT_META,
  type Figure,
  type LectureEstimate,
  type SlideCanvasProps,
  type SlideDeckSpec,
  type SlideLayout,
  type SlideSpec,
} from "@lecture/design-system";
import { renderFormulaHtml } from "@/lib/formula";
import { ActionMenu, type ActionMenuItem, Button, EditorColumns } from "@/ui";
import {
  addSlide,
  duplicateSlide,
  isNewSlide,
  moveSlide,
  moveSlideTo,
  removeSlide,
  type DeckActionResult,
} from "./deck-actions";
import { ElementLibraryModal } from "./ElementLibraryModal";
import { ElementsEditor } from "./ElementsEditor";
import { GroundingPanel } from "./GroundingPanel";
import { emptyFrames, withHint } from "./image-requests";
import { ImageBatchDialog } from "./ImageBatchDialog";
import {
  ADDABLE_PART_LABELS,
  getAddableParts,
  getHiddenTextGroups,
  getInspectorSections,
  resolveInspectorSection,
  type AddablePart,
  type InspectorSection,
} from "./inspector";
import { InspectorDrawer } from "./InspectorDrawer";
import { resolveSlideBanner, type SlideBannerKind } from "./slide-banner";
import { SlideBanner } from "./SlideBanner";
import { SlideFields } from "./SlideFields";
import { SlideImageBox } from "./SlideImageBox";
import { SlideNotes } from "./SlideNotes";
import { SlideTextEditing, type TextFocus } from "./SlideTextEditing";
import { SlideThumbnails } from "./SlideThumbnails";
import { addPart } from "./slide-text";

export function SlideStudio({
  lectureId,
  subjectPack,
  packs,
  deck,
  initialSlideId = null,
  onInitialSlideHandled,
  onOpenOutline,
  onDeckChange,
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
  packs: readonly { id: string; name: string }[];
  deck: SlideDeckSpec;
  initialSlideId?: string | null;
  onInitialSlideHandled?: () => void;
  onOpenOutline: () => void;
  onDeckChange: (next: SlideDeckSpec) => void;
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
  const [requestedSection, setRequestedSection] = useState<InspectorSection>("content");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [textFocus, setTextFocus] = useState<TextFocus | null>(null);
  const [dismissedOutdated, setDismissedOutdated] = useState(false);
  const [dismissedMissingKey, setDismissedMissingKey] = useState<string | null>(null);
  const [dismissedError, setDismissedError] = useState<string | null>(null);
  /** Tăng lên mỗi lần cần mở cột phải. */
  const [settingsRequest, setSettingsRequest] = useState(0);
  const [isNarrow, setIsNarrow] = useState(false);
  const clearTextFocus = useCallback(() => setTextFocus(null), []);
  const drawerTriggerRef = useRef<HTMLButtonElement | null>(null);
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
  const sections = slide ? getInspectorSections(slide) : [];
  const activeSection = slide ? resolveInspectorSection(slide, requestedSection) : "content";

  useEffect(() => {
    if (!slide) return;
    if (selection.id !== slide.slide_id || selection.idx !== safeIdx) {
      // Vừa có yêu cầu mở slide khác (hoàn tác, sang từ Lời đọc) thì không ghi đè yêu cầu đó.
      setSelection((prev) =>
        prev === selection ? { id: slide.slide_id, idx: safeIdx } : prev
      );
    }
  }, [slide, selection, safeIdx]);

  useEffect(() => {
    if (!slide) return;
    if (activeSection !== requestedSection) {
      setRequestedSection(activeSection);
    }
  }, [slide, activeSection, requestedSection]);

  if (!slide) return null;
  const currentLocked = isSlideLocked(slide.slide_id);
  const isUnsavedNew = isNewSlide(slide.slide_id);
  const hasInspectorAttention = sections.some((section) => section.attention);
  // Chưa tải xong estimate thì vẫn hiện, để ô đang gõ không biến mất.
  const aiImages = estimate?.image_generation_enabled !== false;
  const atMaxSlides =
    estimate !== null && slides.length >= estimate.max_deck_slides;
  const needsReviewUnchecked =
    slide.grounding_status === "needs_review" && !slide.teacher_reviewed;
  const hiddenText = getHiddenTextGroups(slide).length > 0;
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
  const dismissed = new Set<SlideBannerKind>();
  if (dismissedOutdated) dismissed.add("slides_outdated");
  if (dismissedMissingKey !== null && dismissedMissingKey === missingKey) {
    dismissed.add("missing_outputs");
  }
  if (actionError !== null && dismissedError === actionError) dismissed.add("action_error");
  const banner = resolveSlideBanner({
    hasConflict,
    saveError,
    actionError,
    deckLocked: locked,
    slideLocked: currentLocked,
    hiddenText,
    needsReview: needsReviewUnchecked,
    tooDense,
    slidesOutdated,
    missingOutputs,
    dismissed,
  });

  function dismissBanner() {
    if (banner?.kind === "action_error") setDismissedError(actionError);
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

  function updateSlide(patch: Partial<SlideSpec>) {
    onDeckChange({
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

  function openInspectorSection(section: InspectorSection) {
    setRequestedSection(section);
    if (window.matchMedia("(max-width: 1023px)").matches) setDrawerOpen(true);
    else setSettingsRequest((count) => count + 1);
  }

  function applyDeckAction(result: DeckActionResult) {
    onDeckChange(result.deck);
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

  const hasElementsSection = sections.some((section) => section.id === "elements");
  const addMenuItems: ActionMenuItem[] = [
    ...getAddableParts(slide).map((part) => ({
      label: ADDABLE_PART_LABELS[part],
      disabled: currentLocked,
      onSelect: () => handleAddPart(part),
    })),
    {
      label: "Hình ảnh",
      disabled: currentLocked,
      onSelect: () => openInspectorSection("image"),
    },
    ...(hasElementsSection
      ? [
          {
            label: "Khối chuyên môn",
            disabled: currentLocked,
            onSelect: () => openInspectorSection("elements"),
          },
        ]
      : []),
  ];

  const layoutMenuItems: ActionMenuItem[] = (
    Object.entries(SLIDE_LAYOUT_META) as [SlideLayout, { label: string }][]
  ).map(([key, meta]) => ({
    label: meta.label,
    checked: slide.layout === key,
    disabled: currentLocked,
    onSelect: () => updateSlide({ layout: key }),
  }));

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
    // Bấm vào hình thì mở mục Hình ảnh ở cột phải; bàn phím dùng thẳng mục đó.
    <div
      className="[&_[data-slide-image]]:cursor-pointer"
      onClick={(event) => {
        if ((event.target as HTMLElement).closest("[data-slide-image]")) {
          openInspectorSection("image");
        }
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
            escapeDisabled={libraryOpen}
            onClose={() => setDrawerOpen(false)}
          >
            <div className="min-w-0 space-y-3.5">
              <div
                role="tablist"
                aria-label="Phần chỉnh sửa slide"
                className="-mt-1 flex flex-wrap gap-x-3 border-b border-border"
              >
                {sections.map((section) => {
                  const isActive = section.id === activeSection;
                  return (
                    <button
                      key={section.id}
                      type="button"
                      role="tab"
                      aria-selected={isActive}
                      onClick={() => setRequestedSection(section.id)}
                      className={`-mb-px inline-flex cursor-pointer items-center gap-1.5 border-b-2 py-2 text-[13px] ${
                        isActive
                          ? "border-brand-text font-semibold text-fg"
                          : "border-transparent font-medium text-fg-muted hover:text-fg"
                      }`}
                    >
                      <span>{section.label}</span>
                      {section.attention && (
                        <>
                          <span
                            className="inline-block h-2 w-2 rounded-full bg-warning"
                            aria-hidden="true"
                          />
                          <span className="sr-only"> (cần chú ý)</span>
                        </>
                      )}
                    </button>
                  );
                })}
              </div>

              {currentLocked && !locked && (
                <p className="text-xs text-fg-muted">
                  AI đang xử lý slide này.
                </p>
              )}

              <fieldset disabled={currentLocked} className="min-w-0 space-y-3.5">
                {activeSection === "content" && (
                  <SlideFields
                    slide={slide}
                    themeName={deck.theme.name}
                    themeDisabled={locked}
                    onChange={updateSlide}
                    onThemeChange={(name) =>
                      onDeckChange({ ...deck, theme: resolveSlideTheme(name) })
                    }
                  />
                )}

                {activeSection === "image" && (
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
                      onDeckChange({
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
                )}

                {activeSection === "elements" && (
                  <ElementsEditor
                    layout={slide.layout}
                    elements={slide.elements ?? []}
                    onChange={(elements) => updateSlide({ elements })}
                  />
                )}

                {activeSection === "sources" && (
                  <div className="space-y-3">
                    <GroundingPanel
                      key={`${slide.slide_id}:${(slide.source_section_ids ?? []).join(",")}`}
                      lectureId={lectureId}
                      slideId={slide.slide_id}
                      trust={slide}
                      onMarkReviewed={() => updateSlide({ teacher_reviewed: true })}
                    />
                    {slide.grounding_status === "needs_review" && slide.teacher_reviewed && (
                      <p className="text-xs text-fg-muted">
                        Bạn đã xác nhận kiểm tra slide này.
                      </p>
                    )}
                    {slide.grounding_status === "grounded" && (
                      <p className="text-xs text-fg-muted">
                        Nội dung slide đã được đối chiếu với tài liệu nguồn.
                      </p>
                    )}
                    {(slide.source_citations?.length ?? 0) > 0 && (
                      <div className="space-y-1.5 rounded-xl border border-border bg-canvas-subtle p-3">
                        <p className="text-xs font-medium text-fg">Trích dẫn nguồn</p>
                        <ul className="list-disc space-y-1 pl-4 text-xs text-fg-muted">
                          {slide.source_citations.map((citation, idx) => (
                            <li key={`${citation}-${idx}`}>{citation}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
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
          missingOutputs={missingOutputs}
          deckLocked={locked}
          currentLocked={currentLocked}
          onKeepMine={onKeepMine}
          onDiscardConflicted={onDiscardConflicted}
          onSave={onSave}
          onOpenHiddenText={() => openInspectorSection("content")}
          onOpenSources={() => openInspectorSection("sources")}
          onMarkReviewed={() => updateSlide({ teacher_reviewed: true })}
          onOpenOutline={onOpenOutline}
          onDismiss={dismissBanner}
        />

        <div className="flex shrink-0 flex-wrap items-center justify-between gap-2">
          <div
            role="group"
            aria-label="Công cụ sửa slide"
            className="flex flex-wrap items-center gap-2"
          >
            <ActionMenu label="Thêm" items={addMenuItems} />
            <ActionMenu label="Bố cục" items={layoutMenuItems} />
            <ActionMenu label="Khác" align="right" items={moreMenuItems} />
          </div>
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

        <SlideNotes
          value={slide.speaker_notes ?? ""}
          disabled={currentLocked}
          onChange={(speaker_notes) => updateSlide({ speaker_notes })}
        />
      </EditorColumns>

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
    </>
  );
}
