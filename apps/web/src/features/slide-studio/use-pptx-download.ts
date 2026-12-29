"use client";

/** Lưu bản nháp và tải file PowerPoint, có hỏi trước nếu còn slide chưa kiểm tra. */
import { useCallback, useRef } from "react";
import type { Lecture } from "@lecture/design-system";
import { uncheckedSlides } from "@/features/presenter/presenting";
import { downloadPptx } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { saveFile } from "@/lib/download";
import { useAction } from "@/lib/use-action";
import type { DeckDraftState } from "./use-deck-draft";

export function usePptxDownload(lecture: Lecture | null, draft: DeckDraftState) {
  const { token } = useAuth();
  const { busy, error, run } = useAction();
  const confirmedLectureIdRef = useRef<string | null>(null);

  const download = useCallback(() => {
    const deck = draft.deck;
    if (!lecture || !deck) return;

    const pending = uncheckedSlides(deck);
    if (pending.length > 0 && confirmedLectureIdRef.current !== lecture.id) {
      const ok = window.confirm(
        `Còn ${pending.length} slide chưa xác nhận kiểm tra (slide ${pending.join(", ")}). Vẫn tải PowerPoint?`
      );
      if (!ok) return;
      confirmedLectureIdRef.current = lecture.id;
    }

    void run(async () => {
      const result = await draft.flush();
      if (!result.ok) {
        throw new Error(result.error ?? "Chưa lưu được slide. Bạn kiểm tra lại trước khi tiếp tục.");
      }
      saveFile(await downloadPptx(token, lecture.id), `${lecture.title}.pptx`);
    });
  }, [lecture, draft, token, run]);

  return { download, busy, error };
}
