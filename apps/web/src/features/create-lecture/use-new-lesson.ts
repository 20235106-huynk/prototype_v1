"use client";

/** Những gì đang điền ở màn hình tạo bài, tự lưu thành bài nháp và khôi phục khi tải lại. */
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { Material } from "@lecture/design-system";
import { errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import {
  draftPayload,
  isFormSaved,
  withDefaultPages,
  worthSaving,
  type DraftForm,
} from "./draft-form";
import { EMPTY_LESSON } from "./lesson-values";
import { loadDraft } from "./load-draft";
import { mergeForms, type Clash } from "./merge-forms";
import { defaultPages, type PageSelection } from "./page-range";
import { isVersionConflict, useDraft } from "./use-draft";
import { useMaterialUpload } from "./use-material-upload";

const AUTOSAVE_DELAY_MS = 1500;

export function useNewLesson() {
  const { token } = useAuth();
  const router = useRouter();
  const [values, setValues] = useState(EMPTY_LESSON);
  const [material, setMaterial] = useState<Material | null>(null);
  const [pages, setPages] = useState<PageSelection>(defaultPages(1));
  /** false: chưa mở được bài nháp trên địa chỉ, nên chưa hiện form và chưa tự lưu. */
  const [ready, setReady] = useState(false);
  const [restoreError, setRestoreError] = useState("");
  const [restoreAttempt, setRestoreAttempt] = useState(0);
  const [saveError, setSaveError] = useState("");
  const [clashes, setClashes] = useState<Clash[]>([]);
  /** Đang lưu, đọc trang hoặc gọi AI: khóa cả form. */
  const submission = useAction();
  const { saved, missingInputs, conflict, save, keep, recheckMissingInputs } = useDraft();
  const { upload, uploading, error: uploadError } = useMaterialUpload((uploaded) => {
    setMaterial(uploaded);
    setPages(defaultPages(uploaded.page_count));
  });

  const form: DraftForm = { values, material, pages };
  const showForm = (next: DraftForm) => {
    setValues(next.values);
    setMaterial(next.material);
    setPages(next.pages);
  };

  // Địa chỉ có ?draft=<id> nên tải lại trang là mở đúng bài nháp đang điền.
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("draft");
    if (!id) {
      setReady(true);
      return;
    }
    let active = true;
    setRestoreError("");
    loadDraft(token, id)
      .then((loaded) => {
        if (!active) return;
        if (!loaded.form) {
          router.replace(`/lectures/${id}`);
          return;
        }
        showForm(withDefaultPages(loaded.form));
        keep(loaded.lecture, loaded.form);
        setReady(true);
      })
      .catch((err) => {
        if (active) setRestoreError(errorMessage(err));
      });
    return () => {
      active = false;
    };
  }, [token, router, keep, restoreAttempt]);

  const draftId = saved?.lecture.id;
  useEffect(() => {
    // Lưu xong sau khi giáo viên đã sang trang khác thì không được đổi địa chỉ trang đó.
    if (draftId && window.location.pathname === "/lectures/new") {
      window.history.replaceState(null, "", `/lectures/new?draft=${draftId}`);
    }
  }, [draftId]);

  useEffect(() => {
    // Vẫn lưu trong lúc tài liệu đang tải lên và đọc chữ, để không mất thông tin đã gõ.
    const current = { values, material, pages };
    if (!ready || conflict || !worthSaving(current)) return;
    const timer = setTimeout(() => {
      // Số phút đang gõ dở: ô nhập đã tự báo, đợi gõ xong rồi lưu.
      if (draftPayload(current) === null) return;
      save(current)
        .then(() => setSaveError(""))
        .catch((err) => setSaveError(isVersionConflict(err) ? "" : errorMessage(err)));
    }, AUTOSAVE_DELAY_MS);
    return () => clearTimeout(timer);
  }, [ready, conflict, values, material, pages, save]);

  /** Bài nháp bị sửa ở nơi khác: lấy bản mới nhưng giữ những ô giáo viên đang sửa. */
  const loadLatest = () =>
    submission.run(async () => {
      if (!saved) return;
      const latest = await loadDraft(token, saved.lecture.id);
      if (!latest.form) {
        throw new Error(
          "Bài này đã qua bước Chuẩn bị ở nơi khác. Bạn chép lại chữ cần giữ rồi mở bài trong danh sách."
        );
      }
      const merged = mergeForms(saved.form, form, withDefaultPages(latest.form));
      showForm(merged.form);
      setClashes(merged.clashes);
      keep(latest.lecture, latest.form);
    });

  return {
    ...form,
    setValues,
    setMaterial,
    setPages,
    upload,
    uploading,
    uploadError,
    submission,
    ready,
    restoreError,
    retryRestore: () => setRestoreAttempt((attempt) => attempt + 1),
    /** Lưu ngay bản đang điền, trước khi chạy một bước tiếp theo. */
    saveNow: () => save(form),
    saveError,
    isSaved:
      saved !== null && !uploading && !conflict && !saveError && isFormSaved(form, saved.sent),
    /** Bài có tài liệu nhưng không tìm thấy trong danh sách máy chủ trả về. */
    materialNotFound: Boolean(saved?.lecture.material_id) && material === null,
    draftId,
    missingInputs,
    recheckMissingInputs,
    conflict,
    loadLatest,
    clashes,
    dismissClashes: () => setClashes([]),
  };
}
