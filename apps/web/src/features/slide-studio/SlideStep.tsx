"use client";

/** Bước Slide: dùng bản nháp tự lưu và gọi máy chủ để khôi phục, thêm hình, tải PowerPoint. */
import React, { useRef, useState } from "react";
import type { Lecture } from "@lecture/design-system";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { isSlideLocked, writingWholeLecture } from "@/features/lecture-workspace/writing";
import { uncheckedSlides } from "@/features/presenter/presenting";
import {
  attachImage,
  createImages,
  downloadPptx,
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
import { SlideStudio } from "./SlideStudio";
import type { DeckDraftState } from "./use-deck-draft";

export function SlideStep({
  state,
  lecture,
  draft,
}: {
  state: LectureState;
  lecture: Lecture;
  draft: DeckDraftState;
}) {
  const { token, refreshUser } = useAuth();
  const { busy, error, run } = useAction();
  const renderImage = useFreshImages(state.refreshImages);
  const runningRef = useRef(false);
  const confirmedUncheckedDownloadRef = useRef(false);
  const [creatingImages, setCreatingImages] = useState(false);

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
    <div className="space-y-3">
      {error && <Alert variant="danger">{error}</Alert>}
      {lecture.slides_outdated && (
        <Alert variant="warning">Dàn ý đã thay đổi nhưng chưa cập nhật vào slide.</Alert>
      )}
      {lecture.missing_outputs.length > 0 && (
        <Alert variant="warning" title="Slide còn thiếu">
          {lecture.missing_outputs.join(", ")}
        </Alert>
      )}
      <SlideStudio
        lectureId={lecture.id}
        deck={deck}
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
        onAttachImage={(slideId, file) =>
          run(async () => {
            await saveFirst();
            state.setLecture(await attachImage(token, lecture.id, slideId, { file }));
          })
        }
        onRemoveImage={(slideId) =>
          run(async () => {
            await saveFirst();
            state.setLecture(await removeImage(token, lecture.id, slideId));
          })
        }
        onUpdateFigure={(slideId, figure) =>
          run(async () => {
            const content_version = await saveFirst();
            state.setLecture(
              await updateFigure(token, lecture.id, slideId, { content_version, figure })
            );
          })
        }
      />
    </div>
  );
}
