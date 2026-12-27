"use client";

/** Tạo bài: tải tài liệu, điền thông tin. Chưa trừ credit cho tới khi giáo viên đồng ý. */
import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useState } from "react";
import type { Lecture } from "@lecture/design-system";
import { useCostConfirm } from "@/features/cost-confirm/use-cost-confirm";
import { usePacks } from "@/features/subject-packs/use-packs";
import { ApiError, getEstimate, proposeOutline, quickCreate } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Button, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { CreateLectureForm } from "./CreateLectureForm";
import { DraftConflict } from "./DraftConflict";
import { MissingInputs } from "./MissingInputs";
import { hasUnreadPages } from "./page-range";
import { readChosenPages } from "./read-chosen-pages";
import { useNewLesson } from "./use-new-lesson";

export function NewLecture() {
  const { token, refreshUser } = useAuth();
  const router = useRouter();
  const { packs } = usePacks();
  const lesson = useNewLesson();
  const { material, pages } = lesson;
  const { busy: submitting, error, run } = lesson.submission;
  const { runPaid, costDialog } = useCostConfirm();
  /** Phần còn thiếu vừa phát hiện khi đọc trang: dừng lại cho giáo viên xem đã. */
  const [newlyMissing, setNewlyMissing] = useState<string[]>([]);

  const open = (lecture: Lecture) => router.push(`/lectures/${lecture.id}`);

  /**
   * Lưu bài và đọc nốt các trang đã chọn. Trả null thì dừng lại, trong hai trường hợp:
   * - Chưa có tài liệu. Các nút đã khóa sẵn lúc này nên không cần báo gì.
   * - Đọc xong mới thấy tài liệu thiếu phần giáo viên chưa được báo: hiện ra để họ xem đã, bấm lại
   *   lần nữa thì đi tiếp.
   */
  const prepare = async (): Promise<Lecture | null> => {
    if (!material) return null;
    setNewlyMissing([]);
    const alreadyShown = lesson.missingInputs;
    const lecture = await lesson.saveNow();
    let missing = lecture.missing_inputs;
    if (hasUnreadPages(material, pages)) {
      const read = await readChosenPages(token, material, pages);
      missing = await lesson.recheckMissingInputs(lecture.id);
      lesson.setMaterial(read);
    }
    const unseen = missing.filter((item) => !alreadyShown.includes(item));
    setNewlyMissing(unseen);
    return unseen.length === 0 ? lecture : null;
  };

  const openAfterRun = (lecture: Lecture) => {
    refreshUser();
    open(lecture);
  };

  const submit = () =>
    run(async () => {
      const lecture = await prepare();
      if (!lecture) return;
      const agreed = await runPaid({
        title: "Hết lượt đề xuất dàn ý miễn phí hôm nay",
        quote: async () => (await getEstimate(token, lecture.id)).outline_cost,
        start: async (expected_cost) => {
          try {
            await proposeOutline(token, lecture.id, { expected_cost });
          } catch (err) {
            // Máy chủ chưa làm phần này (501) thì vẫn mở bài để tự viết dàn ý.
            if (!(err instanceof ApiError && err.status === 501)) throw err;
          }
        },
      });
      if (agreed) openAfterRun(lecture);
    });

  const submitManual = () =>
    run(async () => {
      const lecture = await prepare();
      // Mở thẳng bước Dàn ý để giáo viên tự viết ngay, thay vì quay lại bước Chuẩn bị.
      if (lecture) router.push(`/lectures/${lecture.id}?step=outline`);
    });

  const submitQuick = () =>
    run(async () => {
      const lecture = await prepare();
      if (!lecture) return;
      const agreed = await runPaid({
        title: "Tạo nhanh: tự lên dàn ý và soạn slide",
        quote: async () => (await getEstimate(token, lecture.id)).slides_cost,
        start: () => quickCreate(token, lecture.id),
      });
      if (agreed) openAfterRun(lecture);
    });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Chuẩn bị bài mới</CardTitle>
        {lesson.isSaved && <p className="text-sm text-fg-muted">Đã lưu bản nháp.</p>}
      </CardHeader>
      <CardContent className="space-y-4">
        {error && <Alert variant="danger">{error}</Alert>}
        {lesson.uploadError && (
          <Alert variant="danger" title="Chưa tải được file lên">
            {lesson.uploadError}
          </Alert>
        )}
        {lesson.conflict && (
          <DraftConflict
            disabled={submitting || lesson.uploading}
            onUseServerVersion={lesson.takeServerVersion}
            onKeepMine={lesson.keepMine}
          />
        )}
        {lesson.saveError && (
          <Alert variant="warning" title="Chưa lưu được bản nháp">
            {lesson.saveError}
          </Alert>
        )}
        {lesson.materialNotFound && (
          <Alert variant="warning" title="Chưa mở được tài liệu của bài này">
            Bài nháp dùng một tài liệu cũ không còn trong danh sách gần đây. Tài liệu vẫn được giữ
            trong bài và thông tin bạn sửa vẫn được lưu. Bạn{" "}
            <Link href={`/lectures/${lesson.draftId}`} className="underline">
              mở bài
            </Link>{" "}
            để soạn tiếp, hoặc chọn file khác bên dưới.
          </Alert>
        )}
        <MissingInputs items={lesson.missingInputs} />
        {lesson.draftLoaded ? (
          <CreateLectureForm
            packs={packs}
            values={lesson.values}
            onChange={lesson.setValues}
            material={material}
            pages={pages}
            onPagesChange={lesson.setPages}
            onLessonChange={lesson.setLesson}
            lostItemId={lesson.lostItemId}
            onFilesChange={lesson.upload}
            onCancelUpload={lesson.cancelUpload}
            onChooseMaterial={lesson.chooseMaterial}
            uploading={lesson.uploading}
            submitting={submitting}
            onSubmit={submit}
            onManualOutline={submitManual}
            onQuickCreate={submitQuick}
          />
        ) : lesson.restoreError ? (
          <Alert variant="danger" title="Chưa mở được bản nháp">
            <p>{lesson.restoreError} Bản nháp trên máy chủ không bị thay đổi.</p>
            <Button
              type="button"
              size="sm"
              variant="secondary"
              className="mt-2"
              onClick={lesson.retryRestore}
            >
              Thử lại
            </Button>
          </Alert>
        ) : (
          <p className="text-sm">Đang mở bản nháp...</p>
        )}
        {newlyMissing.length > 0 && (
          <Alert variant="warning" title="Đã đọc xong các trang bạn chọn">
            Tài liệu còn thiếu: {newlyMissing.join(", ")}. Bạn bấm lại nút bên trên nếu vẫn muốn đi
            tiếp.
          </Alert>
        )}
        {costDialog}
      </CardContent>
    </Card>
  );
}
