"use client";

/** Xem trước và sửa từng slide. Lưu không tốn credit và không tạo lại video. */
import React, { useEffect, useRef, useState } from "react";
import {
  fitSlide,
  ResponsiveSlideViewport,
  resolveSlideTheme,
  SLIDE_LAYOUT_META,
  SLIDE_THEME_LIST,
  type Figure,
  type LectureEstimate,
  type SlideCanvasProps,
  type SlideDeckSpec,
  type SlideSpec,
  type SlideThemeName,
} from "@lecture/design-system";
import { renderFormulaHtml } from "@/lib/formula";
import { Alert, Button, EditorColumns, Select } from "@/ui";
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
import { withHint } from "./image-requests";
import { ImageBatchPanel } from "./ImageBatchPanel";
import {
  getInspectorSections,
  resolveInspectorSection,
  type InspectorSection,
} from "./inspector";
import { InspectorDrawer } from "./InspectorDrawer";
import { SlideFields } from "./SlideFields";
import { SlideImageBox } from "./SlideImageBox";
import { SlideThumbnails } from "./SlideThumbnails";

export function SlideStudio({
  lectureId,
  subjectPack,
  packs,
  deck,
  initialSlideId = null,
  onInitialSlideHandled,
  notices,
  onOpenOutline,
  onDeckChange,
  renderImage,
  showCitations,
  estimate,
  dirty,
  saving,
  saveError,
  hasConflict,
  busy,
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
  /** Thông báo về cả bộ slide, hiện ở đầu cột giữa. */
  notices?: React.ReactNode;
  onOpenOutline: () => void;
  onDeckChange: (next: SlideDeckSpec) => void;
  renderImage?: SlideCanvasProps["renderImage"];
  showCitations: boolean;
  estimate: LectureEstimate | null;
  dirty: boolean;
  saving: boolean;
  saveError: string | null;
  hasConflict: boolean;
  busy: boolean;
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
  const [requestedSection, setRequestedSection] = useState<InspectorSection>("content");
  const [drawerOpen, setDrawerOpen] = useState(false);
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
      setSelection({ id: slide.slide_id, idx: safeIdx });
    }
  }, [slide, selection.id, selection.idx, safeIdx]);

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

  function updateSlide(patch: Partial<SlideSpec>) {
    onDeckChange({
      ...deck,
      slides: slides.map((s, idx) => (idx === safeIdx ? { ...s, ...patch } : s)),
    });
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

  return (
    <>
      <EditorColumns
        list={
          <div className="space-y-2">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              className="w-full"
              onClick={onOpenOutline}
            >
              Xem dàn ý
            </Button>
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
            />
          </div>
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
                  Slide này đang được AI xử lý. Bạn vẫn có thể chuyển sang slide khác để sửa.
                </p>
              )}

              <fieldset disabled={currentLocked} className="min-w-0 space-y-3.5">
                {activeSection === "content" && (
                  <SlideFields slide={slide} onChange={updateSlide} showElements={false} />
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
                    onRemove={() => onRemoveImage(slide.slide_id)}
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
        {notices}
        {locked && (
          <p className="text-sm text-fg-muted">Hệ thống đang soạn, bạn chờ xong rồi sửa tiếp.</p>
        )}
        {hasConflict && (
          <Alert variant="warning" title="Slide đã được đổi ở nơi khác">
            <p>
              Trong lúc bạn sửa, slide đã thay đổi ở nơi khác. Bạn muốn giữ bản đang sửa hay bỏ
              để xem bản mới?
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button type="button" size="sm" onClick={onKeepMine}>
                Giữ bản đang sửa
              </Button>
              <Button type="button" size="sm" variant="secondary" onClick={onDiscardConflicted}>
                Bỏ, xem bản mới
              </Button>
            </div>
          </Alert>
        )}
        {/* Màn hình hẹp: slide nằm trên, các nút sửa nằm dưới. */}
        <div className="order-1 space-y-3 lg:order-none">
          <div className="flex flex-wrap items-center gap-2">
            <div className="w-48">
              <Select
                aria-label="Màu slide"
                disabled={locked}
                value={deck.theme.name}
                onChange={(e) =>
                  onDeckChange({
                    ...deck,
                    theme: resolveSlideTheme(e.target.value as SlideThemeName),
                  })
                }
              >
                {SLIDE_THEME_LIST.map((theme) => (
                  <option key={theme.name} value={theme.name}>
                    Màu: {theme.label}
                  </option>
                ))}
              </Select>
            </div>
            {saving ? (
              <span className="text-xs text-fg-muted">Đang lưu…</span>
            ) : saveError ? (
              <>
                <span className="text-xs text-danger">Chưa lưu được</span>
                <Button type="button" size="sm" variant="secondary" disabled={locked} onClick={onSave}>
                  Lưu lại
                </Button>
              </>
            ) : dirty ? (
              <Button
                type="button"
                size="sm"
                variant="secondary"
                disabled={locked || hasConflict}
                onClick={onSave}
              >
                Lưu
              </Button>
            ) : (
              <span className="text-xs text-fg-muted">Đã lưu</span>
            )}
            <Button type="button" variant="ghost" size="sm" onClick={confirmReload}>
              Tải bản mới
            </Button>
            {hasPreviousDeck && (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={locked}
                onClick={confirmRestore}
              >
                Khôi phục bộ slide trước
              </Button>
            )}
            <Button
              type="button"
              variant="secondary"
              size="sm"
              className="ml-auto"
              disabled={busy}
              onClick={onDownload}
            >
              Tải PowerPoint
            </Button>
          </div>
          {saveError && <Alert variant="danger">Chưa lưu được: {saveError}</Alert>}

          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant="secondary"
              disabled={locked || atMaxSlides}
              onClick={() => applyDeckAction(addSlide(deck, safeIdx))}
            >
              Thêm slide sau
            </Button>
            <Button
              type="button"
              size="sm"
              variant="secondary"
              title="Bản sao không kèm hình"
              disabled={locked || atMaxSlides || needsReviewUnchecked}
              onClick={() => applyDeckAction(duplicateSlide(deck, safeIdx))}
            >
              Nhân bản
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={locked || safeIdx === 0}
              onClick={() => applyDeckAction(moveSlide(deck, safeIdx, -1))}
            >
              Chuyển trái
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={locked || safeIdx === slides.length - 1}
              onClick={() => applyDeckAction(moveSlide(deck, safeIdx, 1))}
            >
              Chuyển phải
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={locked || slides.length <= 1 || currentLocked}
              onClick={confirmRemoveSlide}
            >
              Xóa slide
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={currentLocked || aiBusy || busy || isUnsavedNew}
              onClick={() => onRewrite(slide.slide_id)}
            >
              AI soạn lại slide này
              {estimate && ` (${estimate.slide_rewrite_cost} credit)`}
            </Button>
            {slide.previous_slide && (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={busy || currentLocked}
                onClick={() => onRestoreSlide(slide.slide_id)}
              >
                Khôi phục slide này
              </Button>
            )}
            <span className="text-xs text-fg-muted">Bản sao không kèm hình.</span>
          </div>
          {atMaxSlides && estimate && (
            <p className="text-xs text-fg-muted">Bài đã đủ {estimate.max_deck_slides} slide.</p>
          )}
          {needsReviewUnchecked && (
            <p className="text-xs text-fg-muted">
              Bấm Tôi đã kiểm tra trước khi nhân bản slide này.
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs text-fg-muted">{SLIDE_LAYOUT_META[slide.layout]?.label}</p>
          <Button
            ref={drawerTriggerRef}
            type="button"
            size="sm"
            variant="secondary"
            className="lg:hidden"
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

        <div
          data-slide-preview
          className="mx-auto w-full lg:max-w-[max(24rem,calc((100dvh-22rem)*16/9))]"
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
        {tooDense && (
          <Alert variant="warning" title="Slide nhiều chữ quá">
            Chữ đã phải thu nhỏ nên học sinh cuối lớp khó đọc. Bạn nên rút gọn hoặc tách bớt ý
            sang slide khác.
          </Alert>
        )}
        <div className="order-2 space-y-3 lg:order-none">
          <p className="text-xs text-fg-muted">
            Chữ trong file .pptx sửa được. Công thức Toán và hình khoa học là ảnh PNG, muốn sửa thì
            sửa trên web. Phần bạn sửa trong PowerPoint không quay về web.
          </p>

          {aiImages && (
            <ImageBatchPanel
              slides={slides}
              isSlideLocked={isSlideLocked}
              costPerImage={estimate?.image_cost_per_slide ?? null}
              disabled={locked || busy}
              aiDisabled={aiBusy}
              creating={creatingImages}
              warnAiFigure={warnAiFigure}
              onCreate={onCreateImages}
            />
          )}
        </div>
      </EditorColumns>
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
