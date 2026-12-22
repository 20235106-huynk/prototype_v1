"use client";

/** Tạo bài nháp: tải tài liệu, điền thông tin, chưa trừ credit. */
import { useRouter } from "next/navigation";
import React, { useRef, useState } from "react";
import type { Lecture, Material } from "@lecture/design-system";
import { usePacks } from "@/features/subject-packs/use-packs";
import {
  createLecture,
  proposeOutline,
  quickCreate,
  readMaterialPages,
  updateLecture,
  uploadMaterial,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { CreateLectureForm, type PageSelection } from "./CreateLectureForm";
import { EMPTY_LESSON, lessonToPayload } from "./lesson-values";

export function NewLecture() {
  const { token } = useAuth();
  const router = useRouter();
  const { packs } = usePacks();
  const [values, setValues] = useState(EMPTY_LESSON);
  const [material, setMaterial] = useState<Material | null>(null);
  const [pages, setPages] = useState<PageSelection>({ pageStart: 1, pageEnd: 1 });
  // Bài nháp đã tạo ở lần bấm trước nhưng bước sau bị lỗi: dùng lại, không tạo thêm bài.
  const draft = useRef<{ lecture: Lecture; sent: string } | null>(null);
  const { busy, error, run } = useAction();

  const upload = (files: File[]) =>
    run(async () => {
      setMaterial(null);
      const uploaded = await uploadMaterial(token, files);
      setMaterial(uploaded);
      setPages({ pageStart: 1, pageEnd: Math.min(uploaded.page_count, 30) });
    });

  async function prepareDraft(source: Material) {
    const range = { page_start: pages.pageStart, page_end: pages.pageEnd };
    // Tài liệu quá dài chưa được đọc lúc tải lên: đọc đúng khoảng đã chọn.
    if (source.char_count === 0) await readMaterialPages(token, source.id, range);
    const payload = {
      ...lessonToPayload(values),
      material_id: source.id,
      source_page_start: source.page_count > 1 ? range.page_start : null,
      source_page_end: source.page_count > 1 ? range.page_end : null,
    };
    const sent = JSON.stringify(payload);
    const previous = draft.current;
    if (previous?.sent === sent) return previous.lecture;
    const lecture = previous
      ? await updateLecture(token, previous.lecture.id, {
          ...payload,
          content_version: previous.lecture.content_version,
        })
      : await createLecture(token, payload);
    draft.current = { lecture, sent };
    return lecture;
  }

  const submit = () =>
    run(async () => {
      if (!material) return;
      const lecture = await prepareDraft(material);
      // Gọi đề xuất dàn ý ngay để sang trang là thấy tiến độ; nếu khung còn trả 501 hoặc lỗi thì
      // vẫn mở trang bài giảng để xem hoặc tự viết dàn ý.
      try {
        await proposeOutline(token, lecture.id);
      } catch {
        // TODO(PR-FE-10): Chỉ bỏ qua lỗi 501; lỗi khác (402, 409...) phải báo cho giáo viên.
      }
      router.push(`/lectures/${lecture.id}`);
    });

  const submitManual = () =>
    run(async () => {
      if (!material) return;
      const lecture = await prepareDraft(material);
      router.push(`/lectures/${lecture.id}`);
    });

  const submitQuick = () => {
    if (!material) return;
    // TODO(PR-FE-10): Lấy giá slides_cost từ cấu hình/API và thay window.confirm bằng modal chi phí.
    const confirmed = window.confirm(
      "Tạo nhanh sẽ tự lên dàn ý và soạn slide liền mạch (thu phí soạn slide từ đầu, lỗi hoàn đủ). Bạn đồng ý?"
    );
    if (!confirmed) return;
    run(async () => {
      const lecture = await prepareDraft(material);
      await quickCreate(token, lecture.id);
      router.push(`/lectures/${lecture.id}`);
    });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Chuẩn bị bài mới</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && <Alert variant="danger">{error}</Alert>}
        <CreateLectureForm
          packs={packs}
          values={values}
          onChange={setValues}
          material={material}
          pages={pages}
          onPagesChange={setPages}
          onFilesChange={upload}
          busy={busy}
          onSubmit={submit}
          onManualOutline={submitManual}
          onQuickCreate={submitQuick}
        />
      </CardContent>
    </Card>
  );
}
