"use client";

/** Bước Slide: dùng bản nháp tự lưu và gọi máy chủ để khôi phục, thêm hình, soạn lại. */
import React, { useRef, useState } from "react";
import type { Lecture } from "@lecture/design-system";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { isSlideLocked, writingWholeLecture } from "@/features/lecture-workspace/writing";
import { usePacks } from "@/features/subject-packs/use-packs";
import {
  ApiError,
  attachImage,
  createImages,
  getLecture,
  removeImage,
  restoreDeck,
  restoreSlide,
  rewriteSlide,
  updateFigure,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { useFreshImages } from "@/lib/use-fresh-images";
import { isNewSlide } from "./deck-actions";
import { sameFigure } from "./figure-form";
import { SlideStudio } from "./SlideStudio";
import type { DeckDraftState } from "./use-deck-draft";

export function SlideStep({
  state,
  lecture,
  draft,
  initialSlideId,
  onInitialSlideHandled,
  onSelectSlide,
  onOpenOutline,
  onDownload,
  downloadBusy = false,
}: {
  state: LectureState;
  lecture: Lecture;
  draft: DeckDraftState;
  initialSlideId?: string | null;
  onInitialSlideHandled?: () => void;
  onSelectSlide?: (slideId: string) => void;
  onOpenOutline: () => void;
  onDownload: () => void;
  downloadBusy?: boolean;
}) {
  const { token, refreshUser } = useAuth();
  const { busy, error, run } = useAction();
  const renderImage = useFreshImages(state.refreshImages);
  const runningRef = useRef(false);
  const [creatingImages, setCreatingImages] = useState(false);
  const lectureRef = useRef(lecture);
  lectureRef.current = lecture;
  const { packs } = usePacks();
  const subjectPack = packs.find((p) => p.id === lecture.subject_pack);
  const warnAiFigure = (subjectPack?.standards?.figure_kinds?.length ?? 0) > 0;

  const deck = draft.deck;
  if (!deck) return <p className="text-sm text-fg-muted">Bài này chưa có slide.</p>;

  /** Lưu chỗ đang sửa trước, để lệnh chạy sau đó không làm mất. Trả content_version mới nhất. */
  const saveFirst = async () => {
    const result = await draft.flush();
    if (!result.ok) {
      throw new Error(result.error ?? "Chưa lưu được slide. Bạn kiểm tra lại trước khi tiếp tục.");
    }
    return draft.getContentVersion();
  };

  /** Bỏ chỗ chưa lưu rồi tải bản mới (giáo viên đã xác nhận). */
  const discardAndReload = () => {
    draft.resetToServer();
    void state.reload();
  };

  /** Lưu, chạy một lệnh AI rồi tải lại để thấy tiến độ. Chống bấm đúp bằng ref. */
  const startRun = async (action: () => Promise<unknown>) => {
    if (runningRef.current) return;
    runningRef.current = true;
    try {
      await run(async () => {
        await saveFirst();
        await action();
        await state.reload();
        refreshUser();
      });
    } finally {
      runningRef.current = false;
    }
  };

  const handleUndo = async () => {
    const slideId = await draft.undo();
    if (slideId) onSelectSlide?.(slideId);
  };

  return (
    <SlideStudio
      lectureId={lecture.id}
      subjectPack={lecture.subject_pack}
      suggestedElements={subjectPack?.preferred_elements ?? []}
      packs={packs}
      deck={deck}
      initialSlideId={initialSlideId}
      onInitialSlideHandled={onInitialSlideHandled}
      onOpenOutline={onOpenOutline}
      onDeckChange={draft.change}
      canUndo={draft.canUndo}
      onUndo={() => void handleUndo()}
      renderImage={renderImage}
      showCitations={lecture.render_options?.slide.show_citations ?? true}
      estimate={state.estimate}
      dirty={draft.dirty}
      saving={draft.saving}
      saveError={draft.error}
      actionError={error}
      hasConflict={draft.hasConflict}
      slidesOutdated={lecture.slides_outdated}
      missingOutputs={lecture.missing_outputs}
      busy={busy}
      downloadBusy={downloadBusy}
      creatingImages={creatingImages}
      locked={writingWholeLecture(lecture)}
      isSlideLocked={(slideId) => isSlideLocked(lecture, slideId)}
      aiBusy={lecture.active_run !== null}
      hasPreviousDeck={lecture.has_previous_deck}
      warnAiFigure={warnAiFigure}
      onSave={() => void draft.flush()}
      onKeepMine={draft.keepMine}
      onDiscardConflicted={draft.discardConflicted}
      onReload={discardAndReload}
      onRestore={() =>
        run(async () => {
          await saveFirst();
          state.setLecture(await restoreDeck(token, lecture.id));
        })
      }
      onRestoreSlide={(slideId) =>
        run(async () => {
          await saveFirst();
          state.setLecture(await restoreSlide(token, lecture.id, slideId));
        })
      }
      onDownload={onDownload}
      onRewrite={(slideId) => void startRun(() => rewriteSlide(token, lecture.id, slideId))}
      onCreateImages={async (slideIds) => {
        const ids = Array.from(new Set(slideIds)).filter((id) => !isNewSlide(id));
        if (ids.length === 0 || runningRef.current) return;
        setCreatingImages(true);
        try {
          await startRun(() =>
            createImages(token, lecture.id, {
              slides: ids.map((slide_id) => ({ slide_id })),
            })
          );
        } finally {
          setCreatingImages(false);
        }
      }}
      onCreateLibraryImage={async (slideId, imagePrompt, kind) => {
        if (isNewSlide(slideId) || runningRef.current) return;
        setCreatingImages(true);
        try {
          await startRun(() =>
            createImages(token, lecture.id, {
              slides: [{ slide_id: slideId, image_prompt: imagePrompt, kind }],
            })
          );
        } finally {
          setCreatingImages(false);
        }
      }}
      onAttachImage={(slideId, file) =>
        run(async () => {
          await saveFirst();
          state.setLecture(await attachImage(token, lecture.id, slideId, { file }));
        })
      }
      onAttachLibraryImage={(slideId, elementId) =>
        run(async () => {
          await saveFirst();
          state.setLecture(
            await attachImage(token, lecture.id, slideId, { element_id: elementId })
          );
        })
      }
      onRemoveImage={(slideId) =>
        run(async () => {
          await saveFirst();
          state.setLecture(await removeImage(token, lecture.id, slideId));
        })
      }
      onUpdateFigure={async (slideId, figure) => {
        const initialFigure = lectureRef.current.deck?.slides.find(
          (s) => s.slide_id === slideId
        )?.figure;
        let content_version = await saveFirst();
        for (let attempt = 0; attempt < 3; attempt += 1) {
          const latestSlide = lectureRef.current.deck?.slides.find(
            (s) => s.slide_id === slideId
          );
          if (!latestSlide || latestSlide.image_source !== "drawn") return;
          try {
            const updated = await updateFigure(token, lecture.id, slideId, {
              content_version,
              figure,
            });
            lectureRef.current = updated;
            state.setLecture(updated);
            return;
          } catch (err) {
            if (
              err instanceof ApiError &&
              err.conflict?.code === "version_conflict" &&
              attempt < 2
            ) {
              const fresh = await getLecture(token, lecture.id);
              lectureRef.current = fresh;
              state.setLecture(fresh);
              const freshSlide = fresh.deck?.slides.find((s) => s.slide_id === slideId);
              if (
                !freshSlide ||
                freshSlide.image_source !== "drawn" ||
                !freshSlide.figure ||
                !initialFigure ||
                !sameFigure(freshSlide.figure, initialFigure)
              ) {
                return;
              }
              content_version = fresh.content_version;
              continue;
            }
            throw err;
          }
        }
      }}
    />
  );
}
