"use client";

/** Bước Slide: giữ bản đang sửa và gọi máy chủ để lưu, khôi phục, thêm hình, tải PowerPoint. */
import React, { useEffect, useState } from "react";
import type { Lecture, SaveDeckPayload, SlideDeckSpec } from "@lecture/design-system";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { writingContent } from "@/features/lecture-workspace/writing";
import {
  attachImage,
  createImages,
  downloadPptx,
  restoreDeck,
  rewriteSlide,
  saveDeck,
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

  /** Lưu chỗ đang sửa trước, để lệnh chạy sau đó không làm mất. */
  const saveFirst = async () => {
    if (dirty) state.setLecture(await saveDeck(token, lecture.id, payload));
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
        locked={writingContent(lecture)}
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
      />
    </div>
  );
}
