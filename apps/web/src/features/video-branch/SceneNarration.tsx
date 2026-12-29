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
import { Alert, Badge, Button, FieldLabel, Textarea } from "@/ui";
import { PronunciationInlinePanel } from "./PronunciationInlinePanel";

export type SceneNarrationSlide = NarrationSlide & Pick<SlideSpec, "slide_number">;

export interface SceneNarrationProps {
  slide: SceneNarrationSlide;
  allSlides: readonly SceneNarrationSlide[];
  outdatedSlideIds: readonly string[];
  waitingSlideIds: readonly string[];
  symbolSlideIds: readonly string[];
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

  return (
    <div className="space-y-2 rounded-xl border border-border bg-surface-elevated p-3">
      {waitingSlides.length > 0 && (
        <Alert variant="warning">
          {waitingSlides.length} slide có lời đọc bạn từng sửa đang chờ bạn chọn (Slide{" "}
          {waitingSlides.map((item) => item.slide_number).join(", ")}).
        </Alert>
      )}

      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <FieldLabel htmlFor={`scene-narration-${slide.slide_id}`} className="mb-0">
            Cảnh {slide.slide_number}: {slide.title || "Chưa có tiêu đề"}
          </FieldLabel>
          {isOutdated && <Badge variant="warning">Lời đọc cần xem lại</Badge>}
          {hasSymbol && <Badge variant="warning">Lời đọc còn ký hiệu</Badge>}
          <p
            className={`text-xs text-fg-muted sm:ml-auto ${previewCost > 0 ? "" : "hidden sm:block"}`}
          >
            Còn {previewsLeft} lượt nghe thử miễn phí hôm nay
            {previewCost > 0 && ` (vượt hạn mức thu ${previewCost} credit/lượt mới)`}.
          </p>
        </div>

        <Textarea
          ref={textareaRef}
          id={`scene-narration-${slide.slide_id}`}
          data-scene-editing="true"
          rows={3}
          value={slide.narration_script}
          onChange={(e) => onChange(slide.slide_id, e.target.value)}
          placeholder="Nhập lời đọc cho cảnh này..."
        />

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={previewDisabled || !slide.narration_script.trim()}
            onClick={() => onPreview(slide.slide_id)}
          >
            Nghe cảnh này{previewCost > 0 && ` (${previewCost} credit)`}
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={openPronunciation}
          >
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
            <>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => textareaRef.current?.focus()}
              >
                Tự sửa
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={confirmDisabled}
                onClick={() => onConfirm(slide.slide_id)}
              >
                Vẫn khớp
              </Button>
            </>
          )}
          <Button
            type="button"
            size="sm"
            loading={saving}
            disabled={!dirty || saveDisabled}
            onClick={onSave}
          >
            Lưu lời đọc
          </Button>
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
    </div>
  );
}
