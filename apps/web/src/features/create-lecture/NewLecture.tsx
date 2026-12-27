"use client";

/** Tạo bài: tải tài liệu, điền thông tin. Chưa trừ credit cho tới khi giáo viên đồng ý. */
import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useEffect, useState } from "react";
import type { Lecture, Material } from "@lecture/design-system";
import { usePacks } from "@/features/subject-packs/use-packs";
import { ApiError, getEstimate, proposeOutline, quickCreate } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Button, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { CostConfirmDialog } from "./CostConfirmDialog";
import { CreateLectureForm } from "./CreateLectureForm";
import { DraftConflict } from "./DraftConflict";
import { MissingInputs } from "./MissingInputs";
import { hasUnreadPages } from "./page-range";
import { readChosenPages } from "./read-chosen-pages";
import { useNewLesson } from "./use-new-lesson";

/** Việc tốn credit đang chờ giáo viên đồng ý. */
interface PendingCharge {
  title: string;
  cost: number;
  start: () => Promise<void>;
}

type NextStep = "outline" | "manual" | "quick";

export function NewLecture() {
  const { token, user, refreshUser } = useAuth();
  const router = useRouter();
  const { packs } = usePacks();
  const lesson = useNewLesson();
  const { material, pages } = lesson;
  const { busy: submitting, error, run } = lesson.submission;
  const [charge, setCharge] = useState<PendingCharge | null>(null);
  /** Phần còn thiếu vừa phát hiện khi đọc trang: dừng lại cho giáo viên xem đã. */
  const [newlyMissing, setNewlyMissing] = useState<string[]>([]);

  /** Nút giáo viên đã bấm trong lúc tài liệu còn đang đọc: đọc xong thì tự làm tiếp. */
  const [waiting, setWaiting] = useState<{ step: NextStep; materialId: string } | null>(null);
  /** ID tài liệu vừa đọc lỗi khi giáo viên bấm bước tiếp: nhắc bấm Đọc lại phía trên. */
  const [failedMaterialId, setFailedMaterialId] = useState<string | null>(null);

  const open = (lecture: Lecture) => router.push(`/lectures/${lecture.id}`);

  /**
   * Lưu bài và đọc nốt các trang đã chọn. Trả null thì dừng lại, trong bốn trường hợp:
   * - Chưa có tài liệu. Các nút đã khóa sẵn lúc này nên không cần báo gì.
   * - Máy chủ còn đang đọc tài liệu: ghi lại bước vừa bấm để tự làm tiếp (`resumed`) khi đọc xong.
   * - Đọc tài liệu bị lỗi (hoặc chưa sẵn sàng): báo giáo viên bấm Đọc lại ở phần tài liệu phía trên.
   * - Đọc xong mới thấy tài liệu thiếu phần giáo viên chưa được báo: hiện ra để họ xem đã, bấm lại
   *   lần nữa thì đi tiếp.
   */
  const prepare = async (step: NextStep, resumed: boolean): Promise<Lecture | null> => {
    setWaiting(null);
    setFailedMaterialId(null);
    if (!material) return null;
    setNewlyMissing([]);
    const alreadyShown = lesson.missingInputs;
    const lecture = await lesson.saveNow();
    let missing = lecture.missing_inputs;
    const isReading = material.indexing_status === "processing";
    if (resumed || isReading || hasUnreadPages(material, pages)) {
      const read = await readChosenPages(token, material, pages);
      lesson.setMaterial(read);
      if (read.indexing_status === "processing") {
        setWaiting({ step, materialId: read.id });
        return null;
      }
      if (read.indexing_status === "failed") {
        setFailedMaterialId(read.id);
        return null;
      }
      if (read.indexing_status !== "ready") return null;
      missing = await lesson.recheckMissingInputs(lecture.id);
    }
    const unseen = missing.filter((item) => !alreadyShown.includes(item));
    setNewlyMissing(unseen);
    return unseen.length === 0 ? lecture : null;
  };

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

  const submit = (resumed = false) =>
    run(async () => {
      const lecture = await prepare("outline", resumed);
      if (!lecture) return;
      const { outline_cost } = await getEstimate(token, lecture.id);
      if (outline_cost === 0) return propose(lecture);
      setCharge({
        title: "Hết lượt đề xuất dàn ý miễn phí hôm nay",
        cost: outline_cost,
        start: () => propose(lecture),
      });
    });

  const submitManual = (resumed = false) =>
    run(async () => {
      const lecture = await prepare("manual", resumed);
      if (lecture) open(lecture);
    });

  const submitQuick = (resumed = false) =>
    run(async () => {
      const lecture = await prepare("quick", resumed);
      if (!lecture) return;
      const { slides_cost } = await getEstimate(token, lecture.id);
      setCharge({
        title: "Tạo nhanh: tự lên dàn ý và soạn slide",
        cost: slides_cost,
        start: async () => {
          await quickCreate(token, lecture.id);
          refreshUser();
          open(lecture);
        },
      });
    });

  const materialId = material?.id;
  const readingStatus = material?.indexing_status;
  useEffect(() => {
    if (!waiting) return;
    const sameMaterial = waiting.materialId === materialId;
    if (sameMaterial && readingStatus === "processing") return;
    setWaiting(null);
    if (sameMaterial && readingStatus === "failed") {
      setFailedMaterialId(waiting.materialId);
      return;
    }
    // Đổi tài liệu khác, hoặc chưa sẵn sàng, thì đợi giáo viên bấm lại.
    if (!sameMaterial || readingStatus !== "ready") return;
    const steps = { outline: submit, manual: submitManual, quick: submitQuick };
    steps[waiting.step](true);
    // Chỉ chạy khi trạng thái đọc đổi; các hàm submit được tạo lại ở mỗi lần vẽ.
  }, [waiting, materialId, readingStatus]);

  useEffect(() => {
    if (failedMaterialId && (materialId !== failedMaterialId || readingStatus !== "failed")) {
      setFailedMaterialId(null);
    }
  }, [failedMaterialId, materialId, readingStatus]);

  const readingFailed =
    material !== null && material.id === failedMaterialId && material.indexing_status === "failed";

  const updateMaterial = (next: Material) => {
    lesson.setMaterial((current) => (current?.id === next.id ? next : current));
    // Có chữ rồi mới biết tài liệu thiếu gì. Hỏi lỗi thì thôi, bước sau sẽ hỏi lại.
    if (next.indexing_status === "ready" && lesson.draftId) {
      lesson.recheckMissingInputs(lesson.draftId).catch(() => undefined);
    }
  };

  const confirmCharge = () => {
    if (!charge) return;
    setCharge(null);
    run(charge.start);
  };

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
            onMaterialUpdate={updateMaterial}
            uploading={lesson.uploading}
            submitting={submitting}
            onSubmit={() => submit()}
            onManualOutline={() => submitManual()}
            onQuickCreate={() => submitQuick()}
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
        {waiting && (
          <Alert title="Đang đợi đọc xong tài liệu">
            <p>Đọc xong, hệ thống tự làm tiếp bước bạn vừa bấm. Bản nháp đã được lưu.</p>
            <Button
              type="button"
              size="sm"
              variant="secondary"
              className="mt-2"
              onClick={() => setWaiting(null)}
            >
              Không tự làm tiếp
            </Button>
          </Alert>
        )}
        {readingFailed && (
          <Alert variant="danger" title="Chưa đọc được tài liệu">
            <p>
              {material.indexing_error ? `${material.indexing_error} ` : ""}Bạn bấm Đọc lại ở phần
              tài liệu phía trên, đọc xong thì bấm lại nút vừa chọn.
            </p>
          </Alert>
        )}
        {newlyMissing.length > 0 && (
          <Alert variant="warning" title="Đã đọc xong các trang bạn chọn">
            Tài liệu còn thiếu: {newlyMissing.join(", ")}. Bạn bấm lại nút bên trên nếu vẫn muốn đi
            tiếp.
          </Alert>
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
