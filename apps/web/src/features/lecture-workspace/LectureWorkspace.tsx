"use client";

/** Khung làm việc của một bài giảng: giữ bản nháp xuyên suốt bốn màn hình và tiến độ đang chạy. */
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import React, { createContext, useCallback, useEffect, useRef, useState } from "react";
import {
  DEFAULT_RENDER_OPTIONS,
  type Lecture,
  type VideoCustomization,
} from "@lecture/design-system";
import { JobProgressPanel } from "@/features/job-progress/JobProgressPanel";
import { cancelResult } from "@/features/job-progress/run-messages";
import { OutlineStep } from "@/features/outline-review/OutlineStep";
import { useOutlineDraft } from "@/features/outline-review/use-outline-draft";
import { SlideStep } from "@/features/slide-studio/SlideStep";
import { useDeckDraft } from "@/features/slide-studio/use-deck-draft";
import { usePptxDownload } from "@/features/slide-studio/use-pptx-download";
import { LectureBar } from "@/features/top-bar/LectureBar";
import { NarrationStep } from "@/features/video-branch/NarrationStep";
import { useNarrationDraft } from "@/features/video-branch/use-narration-draft";
import { VideoStep } from "@/features/video-branch/VideoStep";
import { cancelRun } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button } from "@/ui";
import { PrepareStep } from "./PrepareStep";
import { StepNav } from "./StepNav";
import {
  resolveScreen,
  screenAccess,
  screenFromPathname,
  screenPath,
  slideScreenView,
  type Screen,
  type SlideView,
} from "./screens";
import { useLecture } from "./use-lecture";
import { useLessonDraft } from "./use-lesson-draft";

export const LectureWorkspaceContext = createContext<{ lecture: Lecture | null }>({
  lecture: null,
});

export function LectureWorkspace({
  lectureId,
  children,
}: {
  lectureId: string;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const screen = screenFromPathname(pathname);
  const { token, refreshUser, signOut } = useAuth();
  const state = useLecture(lectureId);
  const [viewingOutline, setViewingOutline] = useState(false);
  const [requestedSlideId, setRequestedSlideId] = useState<string | null>(null);
  const [presentError, setPresentError] = useState<string | null>(null);
  const cancel = useAction();
  const { lecture, error } = state;
  const view = lecture ? slideScreenView(lecture, viewingOutline) : "outline";

  const lessonDraft = useLessonDraft(lecture);
  const outlineDraft = useOutlineDraft(lecture);
  const allowedScreen =
    lecture && screen !== null && screenAccess(lecture, screen).allowed ? screen : null;
  const onSlides = allowedScreen === "slides" && view === "slides";
  const deckDraft = useDeckDraft(state, onSlides);
  const pptx = usePptxDownload(lecture, deckDraft);
  const narrationDraft = useNarrationDraft(lecture);
  /** Giọng và tùy chọn video vừa chọn, dùng chung cho Lời đọc và Video. null là theo lần làm trước. */
  const [chosenOptions, setChosenOptions] = useState<VideoCustomization | null>(null);
  const videoOptions =
    chosenOptions ?? lecture?.render_options?.video ?? DEFAULT_RENDER_OPTIONS.video;
  /** Cảnh cần mở sẵn khi sang màn hình Lời đọc. */
  const [requestedSceneId, setRequestedSceneId] = useState<string | null>(null);

  /** Kết quả lần bấm Dừng gần nhất, ẩn đi khi có lần chạy khác. */
  const [stopped, setStopped] = useState<{ jobId: string; text: string } | null>(null);
  const activeRunId = lecture?.active_run?.id;
  useEffect(() => {
    if (activeRunId) setStopped((old) => (old && old.jobId !== activeRunId ? null : old));
  }, [activeRunId]);

  // Chặn vào thẳng màn hình đang bị khóa bằng địa chỉ URL.
  useEffect(() => {
    if (!lecture || screen === null) return;
    if (!screenAccess(lecture, screen).allowed) {
      router.replace(screenPath(lecture.id, resolveScreen(lecture, screen)));
    }
  }, [lecture, screen, router]);

  // Khi rời khỏi /slides (bằng thẻ hay nút Quay lại), đặt lại chế độ xem dàn ý và lưu bản nháp slide.
  const prevScreenRef = useRef<Screen | null>(screen);
  const skipNextFlushRef = useRef(false);
  useEffect(() => {
    const prev = prevScreenRef.current;
    prevScreenRef.current = screen;
    if (prev === "slides" && screen !== "slides") {
      setViewingOutline(false);
      if (skipNextFlushRef.current) {
        skipNextFlushRef.current = false;
        return;
      }
      void deckDraft.flush();
    }
  }, [screen, deckDraft.flush]);

  const handleUndo = useCallback(async () => {
    const slideId = await deckDraft.undo();
    if (slideId) setRequestedSlideId(slideId);
  }, [deckDraft.undo]);

  const handleRedo = useCallback(async () => {
    const slideId = await deckDraft.redo();
    if (slideId) setRequestedSlideId(slideId);
  }, [deckDraft.redo]);

  // Phím tắt hoàn tác và làm lại khi đang xem slide.
  useEffect(() => {
    if (!onSlides) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.isComposing || event.keyCode === 229) return;
      if (event.altKey) return;
      const mod = event.ctrlKey || event.metaKey;
      if (!mod) return;

      const key = event.key.toLowerCase();
      const isUndo = key === "z" && !event.shiftKey;
      const isRedo =
        (key === "z" && event.shiftKey) ||
        (key === "y" && !event.shiftKey && event.ctrlKey && !event.metaKey);
      if (!isUndo && !isRedo) return;

      const target =
        event.target instanceof Element
          ? event.target
          : event.target instanceof Node
            ? event.target.parentElement
            : null;
      if (target) {
        const tag = target.tagName;
        if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
        if (
          target instanceof HTMLElement &&
          target.isContentEditable &&
          !target.closest("[data-slide-text]")
        ) {
          return;
        }
      }

      event.preventDefault();
      if (isUndo) {
        void handleUndo();
      } else {
        void handleRedo();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onSlides, handleUndo, handleRedo]);

  if (!lecture) {
    return (
      <>
        <LectureBar />
        <main className="p-4 sm:p-6">
          {error ? <Alert variant="danger">{error}</Alert> : <p>Đang tải bài giảng...</p>}
        </main>
      </>
    );
  }

  const activeRun = lecture.active_run;
  // Các màn hình này vừa khít cửa sổ từ cỡ lg, trang không cuộn.
  const fitted = onSlides || allowedScreen === "narration" || allowedScreen === "video";

  const selectScreen = async (next: Screen) => {
    setPresentError(null);
    setRequestedSceneId(null);
    if (screen === "slides" && next !== "slides") {
      await deckDraft.flush();
      skipNextFlushRef.current = true;
    }
    router.push(screenPath(lecture.id, next));
  };

  const openOutlineFromSlides = async () => {
    setPresentError(null);
    await deckDraft.flush();
    setViewingOutline(true);
  };

  const openPresent = async () => {
    setPresentError(null);
    const result = await deckDraft.flush();
    if (result.ok) {
      router.push(`/present/${lecture.id}`);
      return;
    }
    setPresentError(
      result.error ?? "Chưa lưu được slide. Bạn xử lý xung đột hoặc lưu lại trước khi đứng lớp."
    );
  };

  const stop = (jobId: string) =>
    cancel.run(async () => {
      const result = await cancelRun(token, lecture.id, jobId);
      setStopped({ jobId, text: cancelResult(result) });
      await state.reload();
      refreshUser();
    });

  return (
    <LectureWorkspaceContext.Provider value={{ lecture }}>
      <div className={fitted ? "flex flex-col lg:h-dvh" : undefined}>
        <LectureBar
          title={lecture.title}
          nav={
            <StepNav
              lecture={lecture}
              current={screen}
              onSelect={(next) => void selectScreen(next)}
            />
          }
          actions={
            lecture.deck && (
              <div className="flex items-center gap-2">
                {onSlides && (
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={!deckDraft.canUndo}
                    aria-label="Hoàn tác"
                    title="Hoàn tác (Ctrl+Z)"
                    // Giữ con trỏ trong ô chữ đang gõ.
                    onMouseDown={(event) => event.preventDefault()}
                    onClick={() => void handleUndo()}
                    className="px-2.5 text-sm sm:px-3"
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
                    {/* Từ xl bốn màn hình nằm giữa thanh, chỗ bên phải hẹp lại nên chữ hiện muộn hơn. */}
                    <span className="hidden sm:inline xl:hidden min-[87.5rem]:inline">Hoàn tác</span>
                  </Button>
                )}
                {onSlides && (
                  <span className="hidden lg:inline-flex">
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      loading={pptx.busy}
                      aria-label="Tải PowerPoint"
                      title="Công thức và hình khoa học trong file là ảnh. Phần sửa trong PowerPoint không quay về web."
                      onClick={pptx.download}
                      className="px-2.5 text-sm 2xl:px-3"
                    >
                      {!pptx.busy && (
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
                      <span className="hidden 2xl:inline">Tải PowerPoint</span>
                    </Button>
                  </span>
                )}
                <Link
                  href={`/present/${lecture.id}`}
                  onClick={(event) => {
                    if (
                      event.metaKey ||
                      event.ctrlKey ||
                      event.shiftKey ||
                      event.altKey ||
                      event.button !== 0
                    ) {
                      return;
                    }
                    if (!deckDraft.dirty && !deckDraft.hasConflict) {
                      return;
                    }
                    event.preventDefault();
                    void openPresent();
                  }}
                  className={`block whitespace-nowrap rounded-lg border px-3 py-1.5 text-sm font-semibold ${
                    onSlides
                      ? "border-transparent bg-brand text-fg-on-brand hover:bg-brand-hover"
                      : "border-border bg-surface text-fg hover:bg-surface-muted"
                  }`}
                >
                  Đứng lớp
                </Link>
              </div>
            )
          }
        />
        <main
          className={fitted ? "lg:flex lg:min-h-0 lg:flex-1 lg:flex-col" : undefined}
        >
          <div className="shrink-0 space-y-3 px-4 pt-4 empty:hidden">
            {presentError && <Alert variant="danger">{presentError}</Alert>}
            {onSlides && pptx.error && <Alert variant="danger">{pptx.error}</Alert>}
            {onSlides && deckDraft.notice && (
              <Alert variant="warning">{deckDraft.notice}</Alert>
            )}

            {error && <Alert variant="danger">{error}</Alert>}
            {cancel.error && <Alert variant="danger">{cancel.error}</Alert>}
            {!activeRun && stopped && <Alert>{stopped.text}</Alert>}
            {!activeRun && lecture.last_failed_run && (
              <Alert variant="danger" title="Lần làm gần nhất bị lỗi">
                {lecture.last_failed_run.error_message} Nội dung cũ vẫn còn, bạn có thể thử lại.
              </Alert>
            )}
            {activeRun && (
              <JobProgressPanel
                run={activeRun}
                typicalSeconds={lecture.active_run_typical_seconds}
                message={state.message}
                planText={state.planText}
                agentEvents={state.agentEvents}
                connection={state.connection}
                onReconnect={state.reconnect}
                onSignIn={signOut}
                cancelling={cancel.busy}
                onCancel={() => stop(activeRun.id)}
              />
            )}
          </div>

          {screen === null && children}
          {allowedScreen === "materials" && (
            <div className="mx-auto max-w-[1440px] p-4">
              <PrepareStep
                state={state}
                lecture={lecture}
                draft={lessonDraft}
                onOpenSlides={(nextView: SlideView) => {
                  setViewingOutline(nextView === "outline");
                  router.push(screenPath(lecture.id, "slides"));
                }}
              />
            </div>
          )}
          {allowedScreen === "slides" && view === "outline" && (
            <div className="mx-auto max-w-5xl p-4">
              <OutlineStep
                state={state}
                lecture={lecture}
                draft={outlineDraft}
                onBackToSlides={lecture.deck ? () => setViewingOutline(false) : undefined}
                onSlidesStarted={() => setViewingOutline(false)}
              />
            </div>
          )}
          {allowedScreen === "slides" && view === "slides" && (
            <SlideStep
              state={state}
              lecture={lecture}
              draft={deckDraft}
              initialSlideId={requestedSlideId}
              onInitialSlideHandled={() => setRequestedSlideId(null)}
              onSelectSlide={setRequestedSlideId}
              onOpenOutline={() => void openOutlineFromSlides()}
              onDownload={pptx.download}
              downloadBusy={pptx.busy}
            />
          )}
          {allowedScreen === "narration" && (
            <NarrationStep
              state={state}
              lecture={lecture}
              draft={narrationDraft}
              options={videoOptions}
              onOptionsChange={setChosenOptions}
              initialSlideId={requestedSceneId}
              onEditSlide={(slideId) => {
                setViewingOutline(false);
                setRequestedSlideId(slideId);
                router.push(screenPath(lecture.id, "slides"));
              }}
              onOpenVideo={() => router.push(screenPath(lecture.id, "video"))}
            />
          )}
          {allowedScreen === "video" && (
            <VideoStep
              state={state}
              lecture={lecture}
              draft={narrationDraft}
              options={videoOptions}
              onOptionsChange={setChosenOptions}
              onOpenNarration={(slideId) => {
                setRequestedSceneId(slideId ?? null);
                router.push(screenPath(lecture.id, "narration"));
              }}
            />
          )}
        </main>
      </div>
    </LectureWorkspaceContext.Provider>
  );
}
