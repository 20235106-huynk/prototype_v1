"use client";

/** Những gì đang điền ở màn hình tạo bài, tự lưu thành bài nháp và khôi phục khi tải lại. */
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import type { Material } from "@lecture/design-system";
import { errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { suggestedPages } from "./curriculum-fill";
import {
  draftPayload,
  isFormSaved,
  withDefaultPages,
  worthSaving,
  type VisibleForm,
} from "./draft-form";
import { EMPTY_LESSON } from "./lesson-values";
import { loadDraft } from "./load-draft";
import { defaultPages, type PageSelection } from "./page-range";
import { isVersionConflict, useDraft } from "./use-draft";
import { useMaterialUpload } from "./use-material-upload";
import { useRememberedPages } from "./use-remembered-pages";

const AUTOSAVE_DELAY_MS = 1500;

export function useNewLesson() {
  const { token } = useAuth();
  const router = useRouter();
  const [values, setValues] = useState(EMPTY_LESSON);
  const [material, setMaterial] = useState<Material | null>(null);
  const [pages, setPages] = useState<PageSelection>(defaultPages(1));
  /** false: chưa mở được bài nháp trên địa chỉ, nên chưa hiện form và chưa tự lưu. */
  const [draftLoaded, setDraftLoaded] = useState(false);
  const [restoreError, setRestoreError] = useState("");
  const [restoreAttempt, setRestoreAttempt] = useState(0);
  const [saveError, setSaveError] = useState("");
  /** Đang lưu, đọc trang hoặc gọi AI: khóa cả form. */
  const submission = useAction();
  const { saved, missingInputs, conflict, save, overwrite, markSaved, recheckMissingInputs } =
    useDraft();
  const pagesFor = useRememberedPages(material, pages);
  /** Dùng ref vì tải file xong có thể sau lúc giáo viên chọn bài. */
  const pageLabel = useRef<string | null>(null);
  const setPageLabel = useCallback((label: string | null) => {
    pageLabel.current = label;
  }, []);
  const switchMaterial = (next: Material) => {
    setMaterial(next);
    setPages(pagesFor(next, suggestedPages(pageLabel.current, next.page_count)));
  };
  const uploader = useMaterialUpload(switchMaterial);
  const { upload, uploading, error: uploadError } = uploader;

  const chooseMaterial = (next: Material) => {
    uploader.cancel();
    switchMaterial(next);
  };

  const form: VisibleForm = { values, material, pages };
  const showForm = (next: VisibleForm) => {
    setValues(next.values);
    setMaterial(next.material);
    setPages(next.pages);
  };

  // Địa chỉ có ?draft=<id> nên tải lại trang là mở đúng bài nháp đang điền.
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("draft");
    if (!id) {
      setDraftLoaded(true);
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
        markSaved(loaded.lecture, loaded.form);
        setDraftLoaded(true);
      })
      .catch((err) => {
        if (active) setRestoreError(errorMessage(err));
      });
    return () => {
      active = false;
    };
  }, [token, router, markSaved, restoreAttempt]);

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
    if (!draftLoaded || conflict || !worthSaving(current)) return;
    const timer = setTimeout(() => {
      // Số phút đang gõ dở: ô nhập đã tự báo, đợi gõ xong rồi lưu.
      if (draftPayload(current) === null) return;
      save(current)
        .then(() => setSaveError(""))
        .catch((err) => setSaveError(isVersionConflict(err) ? "" : errorMessage(err)));
    }, AUTOSAVE_DELAY_MS);
    return () => clearTimeout(timer);
  }, [draftLoaded, conflict, values, material, pages, save]);

  /** Lưu ngay bản đang điền, trước khi chạy một bước tiếp theo. */
  const saveNow = async () => {
    const lecture = await save(form);
    setSaveError("");
    return lecture;
  };

  /** Bài nháp bị sửa ở nơi khác: bỏ phần đang gõ, thay form bằng bản trên máy chủ. */
  const takeServerVersion = () =>
    submission.run(async () => {
      if (!draftId) return;
      const onServer = await loadDraft(token, draftId);
      if (!onServer.form) {
        router.replace(`/lectures/${draftId}`);
        return;
      }
      showForm(withDefaultPages(onServer.form));
      markSaved(onServer.lecture, onServer.form);
      setSaveError("");
    });

  /** Bài nháp bị sửa ở nơi khác: lưu phần đang gõ đè lên bản đó. */
  const keepMine = () =>
    submission.run(async () => {
      await overwrite(form);
      setSaveError("");
    });

  return {
    ...form,
    setValues,
    setMaterial,
    setPages,
    setPageLabel,
    upload,
    cancelUpload: uploader.cancel,
    chooseMaterial,
    uploading,
    uploadError,
    submission,
    draftLoaded,
    restoreError,
    retryRestore: () => setRestoreAttempt((attempt) => attempt + 1),
    saveNow,
    saveError,
    isSaved:
      saved !== null && !uploading && !conflict && !saveError && isFormSaved(form, saved.sent),
    /** Bài có tài liệu nhưng không tìm thấy trong danh sách máy chủ trả về. */
    materialNotFound: Boolean(saved?.lecture.material_id) && material === null,
    draftId,
    missingInputs,
    recheckMissingInputs,
    conflict,
    takeServerVersion,
    keepMine,
  };
}
