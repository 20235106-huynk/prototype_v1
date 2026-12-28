"use client";

/** Trang một bài giảng: thanh bước, tiến độ đang chạy và nội dung của bước đang mở. */
import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useEffect, useState } from "react";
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
import { Alert } from "@/ui";
import { PrepareStep } from "./PrepareStep";
import { StepNav } from "./StepNav";
import { defaultStep, type Step } from "./default-step";
import { useLecture } from "./use-lecture";
import { useLessonDraft } from "./use-lesson-draft";

export function LectureWorkspace({
  lectureId,
  startAtOutline: initialStartAtOutline,
}: {
  lectureId: string;
  startAtOutline: boolean;
}) {
  const router = useRouter();
  const { token, refreshUser, signOut } = useAuth();
  const state = useLecture(lectureId);
  const [chosenStep, setChosenStep] = useState<Step | null>(null);
  // Giữ ở Dàn ý khi mở bằng nút tự viết hoặc vừa hủy lượt chạy tại đây.
  const [startAtOutline, setStartAtOutline] = useState(initialStartAtOutline);
  const [presentError, setPresentError] = useState<string | null>(null);
  const cancel = useAction();
  const { lecture, error } = state;
  const step = lecture ? (chosenStep ?? defaultStep(lecture, startAtOutline)) : "prepare";
  const lessonDraft = useLessonDraft(lecture);
  const outlineDraft = useOutlineDraft(lecture);
  const deckDraft = useDeckDraft(state, step === "slides");
  const narrationDraft = useNarrationDraft(lecture);
  /** Kết quả lần bấm Dừng gần nhất, ẩn đi khi có lần chạy khác. */
  const [stopped, setStopped] = useState<{ jobId: string; text: string } | null>(null);
  const activeRunId = lecture?.active_run?.id;
  useEffect(() => {
    if (activeRunId) setStopped((old) => (old && old.jobId !== activeRunId ? null : old));
  }, [activeRunId]);

  if (!lecture) {
    return error ? <Alert variant="danger">{error}</Alert> : <p>Đang tải bài giảng...</p>;
  }

  const activeRun = lecture.active_run;

  const selectStep = async (next: Step) => {
    setPresentError(null);
    if (step === "slides" && next !== "slides") {
      await deckDraft.flush();
    }
    setChosenStep(next);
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
      // Đặt trước khi hủy, vì SSE có thể báo đã dừng sớm hơn câu trả lời của lệnh hủy.
      // Không dùng setChosenStep để sau này bài vẫn tự chuyển sang Slide khi xong.
      if (step === "outline") setStartAtOutline(true);
      const result = await cancelRun(token, lecture.id, jobId);
      setStopped({ jobId, text: cancelResult(result) });
      await state.reload();
      refreshUser();
    });

  return (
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

      <StepNav status={lecture.status} current={step} onSelect={(next) => void selectStep(next)} />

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

      {step === "prepare" && <PrepareStep state={state} lecture={lecture} draft={lessonDraft} />}
      {step === "outline" && <OutlineStep state={state} lecture={lecture} draft={outlineDraft} />}
      {step === "slides" && <SlideStep state={state} lecture={lecture} draft={deckDraft} />}
      {step === "send" && <SendStep state={state} lecture={lecture} draft={narrationDraft} />}
    </div>
  );
}
