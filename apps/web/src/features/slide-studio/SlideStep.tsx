"use client";

/** Bước Slide: giữ bản đang sửa và gọi máy chủ để lưu, khôi phục, thêm hình, tải PowerPoint. */
import React, { useEffect, useState } from "react";
import type { Lecture, SaveDeckPayload, SlideDeckSpec } from "@lecture/design-system";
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
  saveDeck,
  updateFigure,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { saveFile } from "@/lib/download";
import { useAction } from "@/lib/use-action";
import { Alert } from "@/ui";
import { toSaveDeckPayload } from "./save-payload";
import { SlideStudio } from "./SlideStudio";

export function SlideStep({ state, lecture }: { state: LectureState; lecture: Lecture }) {
  const { token, refreshUser } = useAuth();
  const [deck, setDeck] = useState<SlideDeckSpec | null>(lecture.deck);
  const { busy, error, run } = useAction();

  // Chỉ chép lại khi slide trên máy chủ thật sự đổi, để không mất chữ đang sửa.
  const serverDeck = JSON.stringify(lecture.deck);
  useEffect(() => setDeck(JSON.parse(serverDeck)), [serverDeck]);

  if (!deck) return <p className="text-sm text-fg-muted">Bài này chưa có slide.</p>;

  const dirty = JSON.stringify(deck) !== serverDeck;
  const payload: SaveDeckPayload = toSaveDeckPayload(deck, lecture.content_version);

  /** Lưu chỗ đang sửa trước, để lệnh chạy sau đó không làm mất. Trả content_version mới nhất. */
  const saveFirst = async () => {
    if (!dirty) return lecture.content_version;
    const saved = await saveDeck(token, lecture.id, payload);
    state.setLecture(saved);
    return saved.content_version;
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
        deck={deck}
        onDeckChange={setDeck}
        showCitations={lecture.render_options?.slide.show_citations ?? true}
        estimate={state.estimate}
        dirty={dirty}
        busy={busy}
        locked={writingWholeLecture(lecture)}
        isSlideLocked={(slideId) => isSlideLocked(lecture, slideId)}
        aiBusy={lecture.active_run !== null}
        hasPreviousDeck={lecture.has_previous_deck}
        onSave={() => run(saveFirst)}
        onReload={state.reload}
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
