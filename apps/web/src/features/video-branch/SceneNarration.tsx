"use client";

/** Khung sửa và nghe thử lời đọc cho một cảnh đang chọn. */
import React, { useEffect, useRef, useState } from "react";
import type {
  NarrationPreviewTrial,
  NarrationSlide,
  Pronunciation,
  SlideSpec,
} from "@lecture/design-system";
import { extractSelectedTerm } from "@/features/pronunciations/pronunciation-helpers";
import { Alert, Badge, Button } from "@/ui";
import { PronunciationInlinePanel } from "./PronunciationInlinePanel";

/** Còn từ chừng này lượt nghe thử miễn phí trở xuống thì mới nhắc. */
const LOW_PREVIEWS = 5;

export type SceneNarrationSlide = NarrationSlide & Pick<SlideSpec, "slide_number">;

export interface SceneNarrationProps {
  slide: SceneNarrationSlide;
  allSlides: readonly SceneNarrationSlide[];
  outdatedSlideIds: readonly string[];
  waitingSlideIds: readonly string[];
  symbolSlideIds: readonly string[];
  /** Thời lượng cảnh, ví dụ "~0:07" khi mới là ước tính. */
  durationText: string;
  previewsLeft: number;
  previewCost?: number;
  dirty: boolean;
  saving: boolean;
  saveDisabled: boolean;
  rewriteDisabled: boolean;
  previewDisabled: boolean;
  confirmDisabled?: boolean;
  onChange: (slideId: string, narrationScript: string) => void;
  onPreview: (slideId: string) => void;
  onRewrite: (slideId: string) => void;
  onConfirm: (slideId: string) => void;
  onSave: () => void;
  pronunciations: readonly Pronunciation[];
  onPreviewTrial: (slideId: string, trial: NarrationPreviewTrial) => Promise<void>;
  onSavePronunciation: (input: {
    existingId: string | null;
    term: string;
    reading: string;
  }) => Promise<void>;
}

export function SceneNarration({
  slide,
  allSlides,
  outdatedSlideIds,
  waitingSlideIds,
  symbolSlideIds,
  durationText,
  previewsLeft,
  previewCost = 0,
  dirty,
  saving,
  saveDisabled,
  rewriteDisabled,
  previewDisabled,
  confirmDisabled = false,
  onChange,
  onPreview,
  onRewrite,
  onConfirm,
  onSave,
  pronunciations,
  onPreviewTrial,
  onSavePronunciation,
}: SceneNarrationProps): React.JSX.Element {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const [pronunciationOpen, setPronunciationOpen] = useState(false);
  const [initialTerm, setInitialTerm] = useState("");
  const [panelOpenKey, setPanelOpenKey] = useState(0);
  const waitingSlides = allSlides.filter((item) => waitingSlideIds.includes(item.slide_id));
  const isOutdated = outdatedSlideIds.includes(slide.slide_id);
  const hasSymbol = symbolSlideIds.includes(slide.slide_id);

  // Chuyển sang cảnh khác thì đóng ô Cách đọc để tránh nhầm cảnh.
  useEffect(() => {
    setPronunciationOpen(false);
  }, [slide.slide_id]);

  const openPronunciation = () => {
    const el = textareaRef.current;
    const start = el?.selectionStart ?? 0;
    const end = el?.selectionEnd ?? 0;
    setInitialTerm(extractSelectedTerm(slide.narration_script, start, end));
    setPanelOpenKey((key) => key + 1);
    setPronunciationOpen(true);
  };

  const charCount = slide.narration_script.trim().length;
  // Chỉ nhắc hạn mức khi sắp hết, lúc bình thường không cần chiếm chỗ.
  const showPreviewsLeft = previewCost > 0 || previewsLeft <= LOW_PREVIEWS;

  return (
    <div className="space-y-2">
      {waitingSlides.length > 0 && (
        <Alert variant="warning">
          {waitingSlides.length} slide có lời đọc bạn từng sửa đang chờ bạn chọn (Slide{" "}
          {waitingSlides.map((item) => item.slide_number).join(", ")}).
        </Alert>
      )}

      {/* Cả khung là một ô nhập: chữ ở trên, công cụ và nút nghe nằm ngay dưới chữ. */}
      <div className="rounded-2xl border border-border bg-surface shadow-sm transition-colors focus-within:border-brand-text">
        <div className="flex flex-wrap items-center gap-2 px-4 pt-3">
          <label
            htmlFor={`scene-narration-${slide.slide_id}`}
            className="text-xs font-medium text-fg-muted"
          >
            Cảnh {slide.slide_number}: {slide.title || "Chưa có tiêu đề"}
          </label>
          {isOutdated && <Badge variant="warning">Lời đọc cần xem lại</Badge>}
          {hasSymbol && <Badge variant="warning">Lời đọc còn ký hiệu</Badge>}
        </div>

        <textarea
          ref={textareaRef}
          id={`scene-narration-${slide.slide_id}`}
          data-scene-editing="true"
          rows={3}
          value={slide.narration_script}
          onChange={(e) => onChange(slide.slide_id, e.target.value)}
          placeholder="Nhập lời đọc cho cảnh này..."
          // Ô cao dần theo chữ; dài quá thì cuộn bên trong để khung xem trước không bị ép nhỏ.
          className="block max-h-48 min-h-20 w-full resize-none overflow-y-auto bg-transparent px-4 py-2 text-base leading-relaxed text-fg outline-none [field-sizing:content] placeholder:text-fg-muted disabled:opacity-60"
        />

        <div className="flex flex-wrap items-center gap-x-1 gap-y-2 px-2 pb-2">
          <Button type="button" variant="ghost" size="sm" onClick={openPronunciation}>
            Cách đọc
          </Button>
          {(slide.narration_script || isOutdated) && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={rewriteDisabled}
              onClick={() => onRewrite(slide.slide_id)}
            >
              Cho AI viết lại
            </Button>
          )}
          {isOutdated && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={confirmDisabled}
              onClick={() => onConfirm(slide.slide_id)}
            >
              Vẫn khớp
            </Button>
          )}
          <div className="ml-auto flex flex-wrap items-center justify-end gap-2">
            {charCount > 0 && (
              <span className="text-xs tabular-nums text-fg-muted">
                {charCount} ký tự · {durationText}
              </span>
            )}
            {dirty && (
              <Button
                type="button"
                size="sm"
                loading={saving}
                variant="secondary"
                disabled={saveDisabled}
                onClick={onSave}
              >
                Lưu lời đọc
              </Button>
            )}
            <Button
              type="button"
              variant="strong"
              size="sm"
              disabled={previewDisabled || charCount === 0}
              onClick={() => onPreview(slide.slide_id)}
            >
              <svg className="h-3 w-3" viewBox="0 0 12 12" fill="currentColor" aria-hidden="true">
                <path d="M2.5 1.2v9.6a.5.5 0 0 0 .77.42l7.4-4.8a.5.5 0 0 0 0-.84l-7.4-4.8a.5.5 0 0 0-.77.42Z" />
              </svg>
              Nghe cảnh này{previewCost > 0 && ` (${previewCost} credit)`}
            </Button>
          </div>
        </div>
        {showPreviewsLeft && (
          <p className="px-4 pb-3 text-xs text-fg-muted">
            Còn {previewsLeft} lượt nghe thử miễn phí hôm nay
            {previewCost > 0 && ` (vượt hạn mức thu ${previewCost} credit/lượt mới)`}.
          </p>
        )}
      </div>

      {pronunciationOpen && (
        <PronunciationInlinePanel
          key={`${slide.slide_id}-${panelOpenKey}`}
          initialTerm={initialTerm}
          pronunciations={pronunciations}
          previewCost={previewCost}
          previewDisabled={previewDisabled || !slide.narration_script.trim()}
          onPreview={(trial) => onPreviewTrial(slide.slide_id, trial)}
          onSave={onSavePronunciation}
          onClose={() => setPronunciationOpen(false)}
        />
      )}
    </div>
  );
}
