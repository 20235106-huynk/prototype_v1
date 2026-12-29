"use client";

/** Khung sửa và nghe thử lời đọc cho một cảnh đang chọn. */
import React, { useEffect, useRef, useState } from "react";
import type {
  NarrationPreviewTrial,
  NarrationSlide,
  Pronunciation,
  SentenceAudio,
  SlideSpec,
} from "@lecture/design-system";
import { extractSelectedTerm } from "@/features/pronunciations/pronunciation-helpers";
import { Alert, Badge, Button } from "@/ui";
import { PronunciationInlinePanel } from "./PronunciationInlinePanel";
import { SentenceList } from "./SentenceList";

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
  /** Các câu máy chủ đã lưu, kèm giọng nếu có. */
  savedSentences: readonly SentenceAudio[];
  playingText: string | null;
  scenePlaying: boolean;
  trialPlaying: boolean;
  pendingText: string | null;
  previewsLeft: number;
  previewCost?: number;
  /** Phí của nút Nghe cả cảnh; 0 khi mọi câu đã có giọng. */
  scenePreviewCost?: number;
  dirty: boolean;
  saving: boolean;
  saveDisabled: boolean;
  rewriteDisabled: boolean;
  previewDisabled: boolean;
  confirmDisabled?: boolean;
  onChange: (slideId: string, narrationScript: string) => void;
  onPreview: (slideId: string) => void;
  onPlaySentence: (sentence: SentenceAudio) => void;
  onStop: () => void;
  onReadSentence: (slideId: string, text: string, reread: boolean) => void;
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
  savedSentences,
  playingText,
  scenePlaying,
  trialPlaying,
  pendingText,
  previewsLeft,
  previewCost = 0,
  scenePreviewCost = 0,
  dirty,
  saving,
  saveDisabled,
  rewriteDisabled,
  previewDisabled,
  confirmDisabled = false,
  onChange,
  onPreview,
  onPlaySentence,
  onStop,
  onReadSentence,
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
    // Ô vừa sửa có thể đã mất khi các câu được chia lại.
    const el = textareaRef.current?.isConnected ? textareaRef.current : null;
    setInitialTerm(
      el ? extractSelectedTerm(el.value, el.selectionStart, el.selectionEnd) : ""
    );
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

      {/* Cả khung là một ô nhập: các câu ở trên, công cụ và nút nghe cả cảnh nằm ngay dưới. */}
      <div className="rounded-2xl border border-border bg-surface shadow-sm transition-colors focus-within:border-brand-text">
        <div className="flex flex-wrap items-center gap-2 px-4 pt-3">
          <p className="text-xs font-medium text-fg-muted">
            Cảnh {slide.slide_number}: {slide.title || "Chưa có tiêu đề"}
          </p>
          {isOutdated && <Badge variant="warning">Lời đọc cần xem lại</Badge>}
          {hasSymbol && <Badge variant="warning">Lời đọc còn ký hiệu</Badge>}
        </div>

        <SentenceList
          key={slide.slide_id}
          slideId={slide.slide_id}
          script={slide.narration_script}
          saved={savedSentences}
          playingText={playingText}
          pendingText={pendingText}
          readDisabled={previewDisabled}
          previewCost={previewCost}
          onChange={(script) => onChange(slide.slide_id, script)}
          onPlay={onPlaySentence}
          onStop={onStop}
          onRead={(text, reread) => onReadSentence(slide.slide_id, text, reread)}
          onFocusTextarea={(element) => {
            textareaRef.current = element;
          }}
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
              disabled={!scenePlaying && (previewDisabled || charCount === 0)}
              onClick={() => (scenePlaying ? onStop() : onPreview(slide.slide_id))}
            >
              <svg className="h-3 w-3" viewBox="0 0 12 12" fill="currentColor" aria-hidden="true">
                {scenePlaying ? (
                  <path d="M2.5 1.5h2.5v9H2.5zM7 1.5h2.5v9H7z" />
                ) : (
                  <path d="M2.5 1.2v9.6a.5.5 0 0 0 .77.42l7.4-4.8a.5.5 0 0 0 0-.84l-7.4-4.8a.5.5 0 0 0-.77.42Z" />
                )}
              </svg>
              {scenePlaying
                ? "Dừng"
                : `Nghe cả cảnh${scenePreviewCost > 0 ? ` (${scenePreviewCost} credit)` : ""}`}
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
          playing={trialPlaying}
          onStop={onStop}
          onPreview={(trial) => onPreviewTrial(slide.slide_id, trial)}
          onSave={onSavePronunciation}
          onClose={() => setPronunciationOpen(false)}
        />
      )}
    </div>
  );
}
