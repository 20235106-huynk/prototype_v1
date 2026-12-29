"use client";

/** Bước Slide: dùng bản nháp tự lưu và gọi máy chủ để khôi phục, thêm hình, tải PowerPoint. */
import React, { useRef, useState } from "react";
import type { Lecture } from "@lecture/design-system";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { isSlideLocked, writingWholeLecture } from "@/features/lecture-workspace/writing";
import { uncheckedSlides } from "@/features/presenter/presenting";
import { usePacks } from "@/features/subject-packs/use-packs";
import {
  ApiError,
  attachImage,
  createImages,
  downloadPptx,
  getLecture,
  removeImage,
  restoreDeck,
  restoreSlide,
  rewriteSlide,
  updateFigure,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { saveFile } from "@/lib/download";
import { useAction } from "@/lib/use-action";
import { useFreshImages } from "@/lib/use-fresh-images";
import { Alert } from "@/ui";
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
  onOpenOutline,
}: {
  state: LectureState;
  lecture: Lecture;
  draft: DeckDraftState;
  initialSlideId?: string | null;
  onInitialSlideHandled?: () => void;
  onOpenOutline: () => void;
}) {
  const { token, refreshUser } = useAuth();
  const { busy, error, run } = useAction();
  const renderImage = useFreshImages(state.refreshImages);
  const runningRef = useRef(false);
  const confirmedUncheckedDownloadRef = useRef(false);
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

  return (
    <>
      <div className="space-y-3 px-4 pt-4 empty:hidden">
        {error && <Alert variant="danger">{error}</Alert>}
        {lecture.slides_outdated && (
          <Alert variant="warning">Dàn ý đã thay đổi nhưng chưa cập nhật vào slide.</Alert>
        )}
        {lecture.missing_outputs.length > 0 && (
          <Alert variant="warning" title="Slide còn thiếu">
            {lecture.missing_outputs.join(", ")}
          </Alert>
        )}
      </div>
      <SlideStudio
        lectureId={lecture.id}
        subjectPack={lecture.subject_pack}
        packs={packs}
        deck={deck}
        initialSlideId={initialSlideId}
        onInitialSlideHandled={onInitialSlideHandled}
        onOpenOutline={onOpenOutline}
        onDeckChange={draft.change}
        renderImage={renderImage}
        showCitations={lecture.render_options?.slide.show_citations ?? true}
        estimate={state.estimate}
        dirty={draft.dirty}
        saving={draft.saving}
        saveError={draft.error}
        hasConflict={draft.hasConflict}
        busy={busy}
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
        onDownload={() => {
          const pending = uncheckedSlides(deck);
          if (pending.length > 0 && !confirmedUncheckedDownloadRef.current) {
            const ok = window.confirm(
              `Còn ${pending.length} slide chưa xác nhận kiểm tra (slide ${pending.join(", ")}). Vẫn tải PowerPoint?`
            );
            if (!ok) return;
            confirmedUncheckedDownloadRef.current = true;
          }
          void run(async () => {
            await saveFirst();
            saveFile(await downloadPptx(token, lecture.id), `${lecture.title}.pptx`);
          });
        }}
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
    </>
  );
}
