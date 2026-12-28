"use client";

/** Xem trước và sửa từng slide. Lưu không tốn credit và không tạo lại video. */
import React, { useState } from "react";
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
import { Alert, Button, Card, CardContent, Select } from "@/ui";
import { GroundingPanel } from "./GroundingPanel";
import { SlideFields } from "./SlideFields";
import { SlideImageBox } from "./SlideImageBox";

export function SlideStudio({
  lectureId,
  deck,
  onDeckChange,
  renderImage,
  showCitations,
  estimate,
  dirty,
  saving,
  saveError,
  hasConflict,
  busy,
  locked,
  isSlideLocked,
  aiBusy,
  hasPreviousDeck,
  onSave,
  onKeepMine,
  onDiscardConflicted,
  onReload,
  onRestore,
  onRestoreSlide,
  onDownload,
  onRewrite,
  onCreateImage,
  onAttachImage,
  onRemoveImage,
  onUpdateFigure,
}: {
  lectureId: string;
  deck: SlideDeckSpec;
  onDeckChange: (next: SlideDeckSpec) => void;
  renderImage?: SlideCanvasProps["renderImage"];
  showCitations: boolean;
  estimate: LectureEstimate | null;
  dirty: boolean;
  saving: boolean;
  saveError: string | null;
  hasConflict: boolean;
  busy: boolean;
  /** AI đang ghi lại toàn bộ slide nên khóa cả bộ. */
  locked: boolean;
  /** Khóa riêng từng slide đang chạy slide_rewrite hoặc image. */
  isSlideLocked: (slideId: string) => boolean;
  aiBusy: boolean;
  hasPreviousDeck: boolean;
  onSave: () => void;
  onKeepMine: () => void;
  onDiscardConflicted: () => void;
  onReload: () => void;
  onRestore: () => void;
  onRestoreSlide: (slideId: string) => void;
  onDownload: () => void;
  onRewrite: (slideId: string) => void;
  onCreateImage: (slideId: string) => void;
  onAttachImage: (slideId: string, file: File) => void;
  onRemoveImage: (slideId: string) => void;
  onUpdateFigure: (slideId: string, figure: Figure) => void;
}) {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const slides = deck.slides;
  const safeIdx = Math.min(selectedIdx, slides.length - 1);
  const slide = slides[safeIdx];
  if (!slide) return null;
  const currentLocked = isSlideLocked(slide.slide_id);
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

  return (
    <Card>
      <CardContent className="space-y-5">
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
        <div className="flex flex-wrap items-center gap-2">
          <Select
            aria-label="Màu slide"
            className="w-48"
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
          <Button type="button" variant="ghost" onClick={confirmReload}>
            Tải bản mới
          </Button>
          {hasPreviousDeck && (
            <Button type="button" variant="secondary" disabled={locked} onClick={confirmRestore}>
              Khôi phục bộ slide trước
            </Button>
          )}
          <Button type="button" variant="secondary" onClick={onDownload}>
            Tải PowerPoint
          </Button>
          {/* TODO(PR-FE-07): Khi tải PowerPoint, kèm hướng dẫn ngắn về định dạng ảnh PNG. */}
          <span className="text-xs text-fg-muted">
            Công thức Toán và hình khoa học trong file .pptx là ảnh PNG.
          </span>
        </div>
        {saveError && <Alert variant="danger">Chưa lưu được: {saveError}</Alert>}

        {/* TODO(PR-FE-06): Thêm nút thêm, nhân bản, chuyển trái/phải, xóa (khóa khi còn 1 slide);
            đánh lại slide_number, giữ slide_id (slide mới để trống), chuyển selectedIdx theo. */}
        <div className="flex flex-wrap gap-1.5">
          {slides.map((s, idx) => (
            <Button
              key={s.slide_id}
              type="button"
              size="sm"
              variant={idx === safeIdx ? "primary" : "secondary"}
              onClick={() => setSelectedIdx(idx)}
            >
              Slide {s.slide_number}
              {isSlideLocked(s.slide_id) && " · đang xử lý"}
              {s.grounding_status === "needs_review" && !s.teacher_reviewed && " · cần kiểm tra"}
            </Button>
          ))}
        </div>

        <fieldset disabled={currentLocked} className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-7">
            <p className="text-xs text-fg-muted">{SLIDE_LAYOUT_META[slide.layout]?.label}</p>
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
            {tooDense && (
              <Alert variant="warning" title="Slide nhiều chữ quá">
                Chữ đã phải thu nhỏ nên học sinh cuối lớp khó đọc. Bạn nên rút gọn hoặc tách bớt ý
                sang slide khác.
              </Alert>
            )}
            <SlideImageBox
              slide={slide}
              costPerImage={estimate?.image_cost_per_slide ?? null}
              disabled={busy || currentLocked}
              aiDisabled={aiBusy}
              onCreate={() => onCreateImage(slide.slide_id)}
              onAttach={(file) => onAttachImage(slide.slide_id, file)}
              onRemove={() => onRemoveImage(slide.slide_id)}
              onUpdateFigure={(figure) => onUpdateFigure(slide.slide_id, figure)}
            />
          </div>

          <div className="space-y-3.5 lg:col-span-5">
            {currentLocked && !locked && (
              <p className="text-xs text-fg-muted">
                Slide này đang được AI xử lý. Bạn vẫn có thể chuyển sang slide khác để sửa.
              </p>
            )}
            <GroundingPanel
              key={`${slide.slide_id}:${slide.source_section_ids.join(",")}`}
              lectureId={lectureId}
              slideId={slide.slide_id}
              trust={slide}
              onMarkReviewed={() => updateSlide({ teacher_reviewed: true })}
            />
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={aiBusy || busy}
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
            </div>
            <SlideFields slide={slide} onChange={updateSlide} />
          </div>
        </fieldset>
      </CardContent>
    </Card>
  );
}
