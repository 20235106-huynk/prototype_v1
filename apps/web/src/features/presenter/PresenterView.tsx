"use client";

/** Màn hình của giáo viên khi đứng lớp: slide đang chiếu, slide kế tiếp, ghi chú và đồng hồ. */
import React, { useEffect, useState } from "react";
import {
  ResponsiveSlideViewport,
  type SlideCanvasProps,
  type SlideDeckSpec,
} from "@lecture/design-system";
import { renderFormulaHtml } from "@/lib/formula";
import { Alert, Button, Card, CardContent } from "@/ui";
import { formatClock } from "./presenting";
import { SlideStage } from "./SlideStage";

interface PresenterClockProps {
  startedAt: number;
  durationMinutes: number;
  onReset: () => void;
}

/** Đồng hồ tách riêng để chỉ phần này đếm giây, không vẽ lại slide mỗi giây. */
function PresenterClock({ startedAt, durationMinutes, onReset }: PresenterClockProps) {
  const [nowMs, setNowMs] = useState<number | null>(null);

  useEffect(() => {
    setNowMs(Date.now());
    const timer = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  const nowText =
    nowMs !== null
      ? new Date(nowMs).toLocaleTimeString("vi-VN", {
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        })
      : "--:--:--";
  const elapsedSeconds = nowMs !== null ? Math.max(0, Math.floor((nowMs - startedAt) / 1000)) : 0;

  return (
    <div className="flex flex-wrap items-center gap-4">
      <span>
        Giờ hiện tại: <strong className="font-mono">{nowText}</strong>
      </span>
      <span>
        Đã dạy: <strong className="font-mono">{formatClock(elapsedSeconds)}</strong> /{" "}
        {durationMinutes} phút
      </span>
      <Button type="button" variant="ghost" size="sm" onClick={onReset}>
        Đặt lại
      </Button>
    </div>
  );
}

export interface PresenterViewProps {
  deck: SlideDeckSpec;
  slideIndex: number;
  onSlideIndexChange: (index: number) => void;
  hasQuiz: boolean;
  answerShown: boolean;
  onToggleAnswer: () => void;
  startedAt: number;
  onResetTimer: () => void;
  durationMinutes: number;
  showCitations?: boolean;
  renderImage?: SlideCanvasProps["renderImage"];
  audienceOpen: boolean;
  audienceBlocked: boolean;
  onOpenAudience: () => void;
  onSwitchMode?: () => void;
}

export function PresenterView({
  deck,
  slideIndex,
  onSlideIndexChange,
  hasQuiz,
  answerShown,
  onToggleAnswer,
  startedAt,
  onResetTimer,
  durationMinutes,
  showCitations = true,
  renderImage,
  audienceOpen,
  audienceBlocked,
  onOpenAudience,
  onSwitchMode,
}: PresenterViewProps) {
  const slide = deck.slides[slideIndex];
  const nextSlide = deck.slides[slideIndex + 1];
  if (!slide) return null;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface-elevated px-4 py-2.5 text-sm">
        <PresenterClock
          startedAt={startedAt}
          durationMinutes={durationMinutes}
          onReset={onResetTimer}
        />
        <div className="flex flex-wrap items-center gap-2">
          {!audienceOpen && (
            <Button type="button" variant="outline" size="sm" onClick={onOpenAudience}>
              Mở lại cửa sổ học sinh
            </Button>
          )}
          {audienceOpen && (
            <Button type="button" variant="secondary" size="sm" onClick={onOpenAudience}>
              Đưa cửa sổ học sinh lên trước
            </Button>
          )}
          {onSwitchMode && (
            <Button type="button" variant="ghost" size="sm" onClick={onSwitchMode}>
              Đổi cách chiếu
            </Button>
          )}
        </div>
      </div>

      <p className="text-xs text-fg-secondary">
        Kéo cửa sổ học sinh sang màn chiếu rồi bấm vào slide để phóng toàn màn hình.
      </p>

      {audienceBlocked && (
        <Alert variant="warning">
          Trình duyệt đã chặn cửa sổ học sinh. Hãy cho phép bật cửa sổ rồi bấm mở lại.
        </Alert>
      )}
      {!audienceBlocked && !audienceOpen && (
        <Alert variant="info">
          Cửa sổ học sinh đã đóng. Bấm &ldquo;Mở lại cửa sổ học sinh&rdquo; để tiếp tục trình chiếu.
        </Alert>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-3 lg:col-span-2">
          <div className="aspect-video w-full overflow-hidden rounded-xl bg-black">
            <SlideStage
              deck={deck}
              slideIndex={slideIndex}
              showCitations={showCitations}
              revealAnswer={answerShown}
              renderImage={renderImage}
              renderFormulaHtml={renderFormulaHtml}
            />
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Button
              type="button"
              variant="secondary"
              disabled={slideIndex === 0}
              onClick={() => onSlideIndexChange(slideIndex - 1)}
            >
              Trước
            </Button>
            <Button
              type="button"
              disabled={!nextSlide}
              onClick={() => onSlideIndexChange(slideIndex + 1)}
            >
              Tiếp
            </Button>
            {hasQuiz && (
              <Button
                type="button"
                variant={answerShown ? "secondary" : "outline"}
                onClick={onToggleAnswer}
              >
                {answerShown ? "Ẩn đáp án" : "Hiện đáp án"}
              </Button>
            )}
            <span className="text-sm text-fg-secondary">
              Slide {slideIndex + 1} / {deck.slides.length}
            </span>
          </div>
        </div>
        <div className="space-y-3">
          {nextSlide ? (
            <div className="space-y-1">
              <div className="text-xs font-medium text-fg-secondary">Slide kế tiếp</div>
              <ResponsiveSlideViewport
                slide={nextSlide}
                deck={deck}
                totalSlides={deck.slides.length}
                showCitations={showCitations}
                renderImage={renderImage}
                renderFormulaHtml={renderFormulaHtml}
              />
            </div>
          ) : (
            <Card>
              <CardContent className="py-6 text-center text-xs text-fg-secondary">
                Đã đến slide cuối.
              </CardContent>
            </Card>
          )}
          <Card>
            <CardContent className="space-y-1">
              <div className="text-xs font-medium text-fg-secondary">Ghi chú</div>
              <div className="whitespace-pre-wrap text-sm">
                {slide.speaker_notes || "Không có ghi chú."}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
