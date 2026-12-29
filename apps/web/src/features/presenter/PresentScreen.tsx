"use client";

/** Tải bài giảng rồi cho chọn trình chiếu hai màn hình hoặc một màn hình. */
import Link from "next/link";
import React, { useCallback, useEffect, useState } from "react";
import { shownElements, type Lecture } from "@lecture/design-system";
import { getLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { renderFormulaHtml } from "@/lib/formula";
import { replaceImageUrls } from "@/lib/media-urls";
import { useAction } from "@/lib/use-action";
import { useFreshImages } from "@/lib/use-fresh-images";
import { Alert, Button, Card, CardContent } from "@/ui";
import { indexAfterKey, isAnswerKey, uncheckedSlides } from "./presenting";
import { PresenterView } from "./PresenterView";
import { SlideStage } from "./SlideStage";
import { useAudienceWindow } from "./use-audience-window";

type PresentMode = "choose" | "single" | "dual";

export function PresentScreen({ lectureId }: { lectureId: string }) {
  const { token } = useAuth();
  const [lecture, setLecture] = useState<Lecture | null>(null);
  const [{ slideIndex, answerShown }, setSlideState] = useState({
    slideIndex: 0,
    answerShown: false,
  });
  const [mode, setMode] = useState<PresentMode>("choose");
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [hasWarnedUnchecked, setHasWarnedUnchecked] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const { error, run } = useAction();

  useEffect(() => {
    run(async () => setLecture(await getLecture(token, lectureId)));
  }, [run, token, lectureId]);

  const refreshImages = useCallback(async () => {
    const fresh = await getLecture(token, lectureId);
    setLecture((prev) => replaceImageUrls(prev, fresh));
  }, [token, lectureId]);

  const renderImage = useFreshImages(refreshImages);
  const deck = lecture?.deck ?? null;
  const showCitations = lecture?.render_options?.slide.show_citations ?? true;
  const currentSlide = deck?.slides[slideIndex];
  const hasQuiz = currentSlide
    ? shownElements(currentSlide).some((el) => el.type === "mini_quiz")
    : false;

  const changeSlideIndex = useCallback((next: number) => {
    setSlideState((prev) =>
      next === prev.slideIndex ? prev : { slideIndex: next, answerShown: false }
    );
  }, []);

  const toggleAnswer = useCallback(() => {
    setSlideState((prev) => {
      const slide = deck?.slides[prev.slideIndex];
      if (!slide || !shownElements(slide).some((el) => el.type === "mini_quiz")) {
        return prev;
      }
      return { ...prev, answerShown: !prev.answerShown };
    });
  }, [deck]);

  const { isOpen: audienceOpen, blocked: audienceBlocked, openAudienceWindow } =
    useAudienceWindow({
      lectureId,
      deck,
      slideIndex,
      answerShown,
      showCitations,
      onSlideIndexChange: changeSlideIndex,
      onToggleAnswer: toggleAnswer,
    });

  useEffect(() => {
    const syncFullscreen = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
    };
    syncFullscreen();
    document.addEventListener("fullscreenchange", syncFullscreen);
    return () => document.removeEventListener("fullscreenchange", syncFullscreen);
  }, []);

  useEffect(() => {
    if (!deck || mode === "choose") return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.altKey || e.metaKey) return;
      if (isAnswerKey(e.key)) {
        if (hasQuiz) {
          e.preventDefault();
          toggleAnswer();
        }
        return;
      }
      const next = indexAfterKey(e.key, slideIndex, deck.slides.length);
      if (next !== null) {
        e.preventDefault();
        changeSlideIndex(next);
      }
    };
    const handleKeyUp = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.altKey || e.metaKey) return;
      if (e.key === " ") {
        e.preventDefault();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("keyup", handleKeyUp);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("keyup", handleKeyUp);
    };
  }, [deck, mode, slideIndex, hasQuiz, changeSlideIndex, toggleAnswer]);

  const enterFullscreen = () => {
    document.documentElement.requestFullscreen?.().catch(() => {});
  };

  const exitFullscreenIfActive = () => {
    if (document.fullscreenElement) {
      document.exitFullscreen?.().catch(() => {});
    }
  };

  const startSingleScreen = () => {
    setStartedAt((prev) => prev ?? Date.now());
    setHasWarnedUnchecked(true);
    setMode("single");
    enterFullscreen();
  };

  const startDualScreen = () => {
    setStartedAt((prev) => prev ?? Date.now());
    setHasWarnedUnchecked(true);
    openAudienceWindow();
    setMode("dual");
  };

  const resetTimer = useCallback(() => {
    setStartedAt(Date.now());
  }, []);

  if (mode === "single" && deck) {
    return (
      <main className="fixed inset-0 z-50 flex flex-col bg-black text-white">
        {!isFullscreen && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/15 bg-black/90 px-4 py-2 text-xs">
            <span className="text-white/80">
              Slide {slideIndex + 1} / {deck.slides.length}
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <Button type="button" size="sm" onClick={enterFullscreen}>
                Toàn màn hình
              </Button>
              <Button
                type="button"
                size="sm"
                variant="secondary"
                onClick={() => {
                  exitFullscreenIfActive();
                  setMode("choose");
                }}
              >
                Đổi cách chiếu
              </Button>
              <Link
                href={`/lectures/${lectureId}`}
                className="rounded-lg border border-white/25 px-3 py-1.5 text-xs text-white hover:bg-white/10"
              >
                Quay lại bài
              </Link>
            </div>
          </div>
        )}
        <div className="relative min-h-0 flex-1">
          <SlideStage
            deck={deck}
            slideIndex={slideIndex}
            showCitations={showCitations}
            revealAnswer={answerShown}
            renderImage={renderImage}
            renderFormulaHtml={renderFormulaHtml}
          />
          {hasQuiz && (
            <button
              type="button"
              onClick={toggleAnswer}
              className="absolute bottom-2 left-1/2 z-10 -translate-x-1/2 rounded-full border border-white/25 bg-black/75 px-3 py-1 text-xs font-medium text-white backdrop-blur-sm transition-colors hover:bg-black/90"
            >
              {answerShown ? "Ẩn đáp án" : "Hiện đáp án"}
            </button>
          )}
        </div>
      </main>
    );
  }

  const pendingSlides = deck ? uncheckedSlides(deck) : [];

  return (
    <main className="space-y-4 p-4">
      <div className="flex items-center justify-between gap-3">
        <Link href={`/lectures/${lectureId}`} className="text-sm text-brand-text hover:underline">
          Quay lại bài giảng
        </Link>
        {lecture && <span className="text-sm font-medium text-fg-secondary">{lecture.title}</span>}
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {lecture && !deck && <p>Bài này chưa có slide.</p>}

      {deck && mode === "choose" && (
        <div className="mx-auto max-w-2xl space-y-4 pt-6">
          {!hasWarnedUnchecked && pendingSlides.length > 0 && (
            <Alert variant="warning" title="Còn slide chưa kiểm tra">
              Các slide cần kiểm tra: {pendingSlides.join(", ")}.
            </Alert>
          )}
          <Card>
            <CardContent className="space-y-4 p-6">
              <div className="space-y-1">
                <h1 className="text-lg font-semibold">{deck.deck_title}</h1>
                <p className="text-sm text-fg-secondary">
                  Chọn cách trình chiếu phù hợp với lớp học. Dùng phím mũi tên, phím cách hoặc bút
                  trình chiếu để chuyển slide.
                </p>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <Button type="button" size="lg" onClick={startDualScreen}>
                  Hai màn hình
                </Button>
                <Button type="button" size="lg" variant="secondary" onClick={startSingleScreen}>
                  Một màn hình
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {deck && mode === "dual" && lecture && (
        <PresenterView
          deck={deck}
          slideIndex={slideIndex}
          onSlideIndexChange={changeSlideIndex}
          hasQuiz={hasQuiz}
          answerShown={answerShown}
          onToggleAnswer={toggleAnswer}
          startedAt={startedAt ?? Date.now()}
          onResetTimer={resetTimer}
          durationMinutes={lecture.duration_minutes}
          showCitations={showCitations}
          renderImage={renderImage}
          audienceOpen={audienceOpen}
          audienceBlocked={audienceBlocked}
          onOpenAudience={openAudienceWindow}
          onSwitchMode={() => setMode("choose")}
        />
      )}
    </main>
  );
}
