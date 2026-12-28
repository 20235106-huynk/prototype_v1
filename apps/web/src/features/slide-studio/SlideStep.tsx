"use client";

/** Bước Slide: dùng bản nháp tự lưu và gọi máy chủ để khôi phục, thêm hình, tải PowerPoint. */
import React from "react";
import type { Lecture } from "@lecture/design-system";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { isSlideLocked, writingWholeLecture } from "@/features/lecture-workspace/writing";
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

  /** Lưu, chạy một lệnh AI rồi tải lại để thấy tiến độ. */
  const startRun = (action: () => Promise<unknown>) =>
    run(async () => {
      await saveFirst();
      await action();
      await state.reload();
      refreshUser();
    });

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
        onDownload={() =>
          run(async () => {
            await saveFirst();
            saveFile(await downloadPptx(token, lecture.id), `${lecture.title}.pptx`);
          })
        }
        onRewrite={(slideId) => startRun(() => rewriteSlide(token, lecture.id, slideId))}
        onCreateImage={(slideId) =>
          startRun(() => createImages(token, lecture.id, { slides: [{ slide_id: slideId }] }))
        }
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
