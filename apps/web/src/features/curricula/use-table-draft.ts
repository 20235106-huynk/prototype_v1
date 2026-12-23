"use client";

/**
 * Phần sửa chưa lưu được giữ trong bộ nhớ của trang: chuyển sang màn hình khác rồi quay lại vẫn
 * còn. Tải lại hoặc đóng trang thì mất, nên lúc đó trình duyệt hỏi lại.
 */
import { useMemo, useState } from "react";
import type { CurriculumDetail } from "@lecture/design-system";
import { draftFrom, type TableDraft } from "./table-draft";

interface KeptDraft {
  draft: TableDraft;
  /** updated_at của bản trên máy chủ lúc bắt đầu sửa. */
  base: string;
}

const keptDrafts = new Map<string, KeptDraft>();

function warnBeforeLeaving(event: BeforeUnloadEvent) {
  event.preventDefault();
}

export function keepDraft(key: string, kept: KeptDraft | null) {
  if (kept) keptDrafts.set(key, kept);
  else keptDrafts.delete(key);
  if (keptDrafts.size > 0) window.addEventListener("beforeunload", warnBeforeLeaving);
  else window.removeEventListener("beforeunload", warnBeforeLeaving);
}

export function useTableDraft(key: string, curriculum: CurriculumDetail) {
  const [kept, setKept] = useState(() => keptDrafts.get(key) ?? null);
  const [restored] = useState(kept !== null);
  const saved = useMemo(() => draftFrom(curriculum), [curriculum]);

  const update = (next: KeptDraft | null) => {
    keepDraft(key, next);
    setKept(next);
  };

  return {
    draft: kept?.draft ?? saved,
    dirty: kept !== null,
    /** Đang hiện lại phần sửa dở từ lần mở trước. */
    restored: restored && kept !== null,
    /** Máy chủ đã đổi sau khi bắt đầu sửa: lưu bây giờ sẽ đè lên. */
    outdated: kept !== null && kept.base !== curriculum.updated_at,
    change: (draft: TableDraft) =>
      update(
        JSON.stringify(draft) === JSON.stringify(saved)
          ? null
          : { draft, base: kept?.base ?? curriculum.updated_at }
      ),
    discard: () => update(null),
  };
}
