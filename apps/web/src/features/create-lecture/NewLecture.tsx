"use client";

/** Tạo bài: tải tài liệu, điền thông tin. Chưa trừ credit cho tới khi giáo viên đồng ý. */
import { useRouter } from "next/navigation";
import React, { useState } from "react";
import type { Lecture, Material } from "@lecture/design-system";
import { usePacks } from "@/features/subject-packs/use-packs";
import { ApiError, getEstimate, proposeOutline, quickCreate } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { CostConfirmDialog } from "./CostConfirmDialog";
import { CreateLectureForm } from "./CreateLectureForm";
import { MissingInputs } from "./MissingInputs";
import { readChosenPages } from "./read-chosen-pages";
import { useNewLesson } from "./use-new-lesson";

/** Việc tốn credit đang chờ giáo viên đồng ý. */
interface PendingCharge {
  title: string;
  cost: number;
  start: () => Promise<void>;
}

export function NewLecture() {
  const { token, user, refreshUser } = useAuth();
  const router = useRouter();
  const { packs } = usePacks();
  const lesson = useNewLesson();
  const { material, pages, draft } = lesson;
  const { busy, error, run } = lesson.action;
  const [charge, setCharge] = useState<PendingCharge | null>(null);

  const open = (lecture: Lecture) => router.push(`/lectures/${lecture.id}`);

  const readPages = async (source: Material) =>
    lesson.setMaterial(await readChosenPages(token, source, pages));

  const propose = async (lecture: Lecture) => {
    try {
      await proposeOutline(token, lecture.id);
    } catch (err) {
      // Máy chủ chưa làm phần này (501) thì vẫn mở bài để tự viết dàn ý.
      if (!(err instanceof ApiError && err.status === 501)) throw err;
    }
    refreshUser();
    open(lecture);
  };

  const submit = () =>
    run(async () => {
      if (!material) return;
      const lecture = await lesson.saveNow();
      await readPages(material);
      const { outline_cost } = await getEstimate(token, lecture.id);
      if (outline_cost === 0) return propose(lecture);
      setCharge({
        title: "Hết lượt đề xuất dàn ý miễn phí hôm nay",
        cost: outline_cost,
        start: () => propose(lecture),
      });
    });

  const submitManual = () =>
    run(async () => {
      if (!material) return;
      const lecture = await lesson.saveNow();
      await readPages(material);
      open(lecture);
    });

  const submitQuick = () =>
    run(async () => {
      if (!material) return;
      const lecture = await lesson.saveNow();
      const { slides_cost } = await getEstimate(token, lecture.id);
      setCharge({
        title: "Tạo nhanh: tự lên dàn ý và soạn slide",
        cost: slides_cost,
        start: async () => {
          await readPages(material);
          await quickCreate(token, lecture.id);
          refreshUser();
          open(lecture);
        },
      });
    });

  const confirmCharge = () => {
    if (!charge) return;
    setCharge(null);
    run(charge.start);
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Chuẩn bị bài mới</CardTitle>
        {draft && !lesson.saveError && (
          <p className="text-sm text-fg-muted">Đã lưu bản nháp.</p>
        )}
      </CardHeader>
      <CardContent className="space-y-4">
        {error && <Alert variant="danger">{error}</Alert>}
        {lesson.saveError && (
          <Alert variant="warning" title="Chưa lưu được bản nháp">
            {lesson.saveError}
          </Alert>
        )}
        <MissingInputs items={draft?.missing_inputs ?? []} />
        {lesson.restoring ? (
          <p className="text-sm">Đang mở bản nháp...</p>
        ) : (
          <CreateLectureForm
            packs={packs}
            values={lesson.values}
            onChange={lesson.setValues}
            material={material}
            pages={pages}
            onPagesChange={lesson.setPages}
            onFilesChange={lesson.upload}
            busy={busy}
            onSubmit={submit}
            onManualOutline={submitManual}
            onQuickCreate={submitQuick}
          />
        )}
        {charge && (
          <CostConfirmDialog
            title={charge.title}
            cost={charge.cost}
            balance={user?.credit_balance ?? 0}
            onConfirm={confirmCharge}
            onCancel={() => setCharge(null)}
          />
        )}
      </CardContent>
    </Card>
  );
}
