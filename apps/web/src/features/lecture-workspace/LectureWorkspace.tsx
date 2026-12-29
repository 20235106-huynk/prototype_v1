"use client";

/** Khung làm việc của một bài giảng: giữ bản nháp xuyên suốt ba màn hình và tiến độ đang chạy. */
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import React, { createContext, useEffect, useRef, useState } from "react";
import type { Lecture } from "@lecture/design-system";
import { JobProgressPanel } from "@/features/job-progress/JobProgressPanel";
import { cancelResult } from "@/features/job-progress/run-messages";
import { OutlineStep } from "@/features/outline-review/OutlineStep";
import { useOutlineDraft } from "@/features/outline-review/use-outline-draft";
import { SlideStep } from "@/features/slide-studio/SlideStep";
import { useDeckDraft } from "@/features/slide-studio/use-deck-draft";
import { SendStep } from "@/features/video-branch/SendStep";
import { useNarrationDraft } from "@/features/video-branch/use-narration-draft";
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
  const deckDraft = useDeckDraft(state, screen === "slides" && view === "slides");
  const narrationDraft = useNarrationDraft(lecture);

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

  if (!lecture) {
    return error ? <Alert variant="danger">{error}</Alert> : <p>Đang tải bài giảng...</p>;
  }

  const activeRun = lecture.active_run;
  const allowedScreen = screen !== null && screenAccess(lecture, screen).allowed ? screen : null;

  const selectScreen = async (next: Screen) => {
    setPresentError(null);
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
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-xl font-bold">{lecture.title}</h1>
          {lecture.deck && (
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
              className="rounded-xl bg-brand px-5 py-2 text-sm font-semibold text-fg-on-brand"
            >
              Đứng lớp
            </Link>
          )}
        </div>

        <StepNav
          lecture={lecture}
          current={screen}
          onSelect={(next) => void selectScreen(next)}
        />

        {presentError && <Alert variant="danger">{presentError}</Alert>}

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

        {screen === null && children}
        {allowedScreen === "materials" && (
          <PrepareStep
            state={state}
            lecture={lecture}
            draft={lessonDraft}
            onOpenSlides={(nextView: SlideView) => {
              setViewingOutline(nextView === "outline");
              router.push(screenPath(lecture.id, "slides"));
            }}
          />
        )}
        {allowedScreen === "slides" && view === "outline" && (
          <OutlineStep
            state={state}
            lecture={lecture}
            draft={outlineDraft}
            onBackToSlides={lecture.deck ? () => setViewingOutline(false) : undefined}
            onSlidesStarted={() => setViewingOutline(false)}
          />
        )}
        {allowedScreen === "slides" && view === "slides" && (
          <div className="space-y-3">
            <div className="flex justify-end">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => void openOutlineFromSlides()}
              >
                Xem dàn ý
              </Button>
            </div>
            <SlideStep
              state={state}
              lecture={lecture}
              draft={deckDraft}
              initialSlideId={requestedSlideId}
              onInitialSlideHandled={() => setRequestedSlideId(null)}
            />
          </div>
        )}
        {allowedScreen === "video" && (
          <SendStep
            state={state}
            lecture={lecture}
            draft={narrationDraft}
            onEditSlide={(slideId) => {
              setViewingOutline(false);
              setRequestedSlideId(slideId);
              router.push(screenPath(lecture.id, "slides"));
            }}
          />
        )}
      </div>
    </LectureWorkspaceContext.Provider>
  );
}
