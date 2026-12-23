"use client";

/** Những gì đang điền ở màn hình tạo bài, tự lưu thành bài nháp và khôi phục khi tải lại. */
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { Material } from "@lecture/design-system";
import { errorMessage, getLecture, listMaterials, uploadMaterial } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { draftPayload, worthSaving } from "./draft-payload";
import { EMPTY_LESSON, lessonFromLecture } from "./lesson-values";
import { defaultPages, type PageSelection } from "./page-range";
import { useDraft } from "./use-draft";

const AUTOSAVE_DELAY_MS = 1500;
/** Tên máy chủ đặt khi bài chưa có tên; ô "Tên bài" để trống lại cho giáo viên. */
const UNTITLED = "Bài giảng chưa đặt tên";

export function useNewLesson() {
  const { token } = useAuth();
  const router = useRouter();
  const [values, setValues] = useState(EMPTY_LESSON);
  const [material, setMaterial] = useState<Material | null>(null);
  const [pages, setPages] = useState<PageSelection>(defaultPages(1));
  const [restoring, setRestoring] = useState(true);
  const [saveError, setSaveError] = useState("");
  const action = useAction();
  const { draft, save, resume } = useDraft();
  const { run } = action;

  // Địa chỉ có ?draft=<id> nên tải lại trang là mở đúng bài nháp đang điền.
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("draft");
    if (!id) {
      setRestoring(false);
      return;
    }
    run(async () => {
      const lecture = await getLecture(token, id);
      if (lecture.status !== "draft" || lecture.active_run) {
        router.replace(`/lectures/${id}`);
        return;
      }
      if (lecture.material_id) {
        const materials = await listMaterials(token);
        const found = materials.find((item) => item.id === lecture.material_id) ?? null;
        setMaterial(found);
        if (found) {
          const fallback = defaultPages(found.page_count);
          setPages({
            pageStart: lecture.source_page_start ?? fallback.pageStart,
            pageEnd: lecture.source_page_end ?? fallback.pageEnd,
          });
        }
      }
      const restored = lessonFromLecture(lecture);
      setValues(restored.title === UNTITLED ? { ...restored, title: "" } : restored);
      resume(lecture);
    }).finally(() => setRestoring(false));
  }, [token, router, run, resume]);

  const draftId = draft?.id;
  useEffect(() => {
    // Lưu xong sau khi giáo viên đã sang trang khác thì không được đổi địa chỉ trang đó.
    if (draftId && window.location.pathname === "/lectures/new") {
      window.history.replaceState(null, "", `/lectures/new?draft=${draftId}`);
    }
  }, [draftId]);

  useEffect(() => {
    // Vẫn lưu trong lúc tài liệu đang tải lên và đọc chữ, để không mất thông tin đã gõ.
    if (restoring || !worthSaving(values, material)) return;
    const payload = draftPayload(values, material, pages);
    if (!payload) return;
    const timer = setTimeout(() => {
      save(payload)
        .then(() => setSaveError(""))
        .catch((err) => setSaveError(errorMessage(err)));
    }, AUTOSAVE_DELAY_MS);
    return () => clearTimeout(timer);
  }, [restoring, values, material, pages, save]);

  const upload = (files: File[]) =>
    run(async () => {
      setMaterial(null);
      const uploaded = await uploadMaterial(token, files);
      setMaterial(uploaded);
      setPages(defaultPages(uploaded.page_count));
    });

  /** Lưu ngay bản đang điền, trước khi chạy một bước tiếp theo. */
  const saveNow = () => {
    const payload = draftPayload(values, material, pages);
    if (!payload) return Promise.reject(new Error("Số phút phải từ 5 đến 240."));
    return save(payload);
  };

  return {
    values,
    setValues,
    material,
    setMaterial,
    pages,
    setPages,
    upload,
    saveNow,
    draft,
    saveError,
    restoring,
    action,
  };
}
