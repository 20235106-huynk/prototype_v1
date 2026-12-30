"use client";

/** Tạo bài mới: tải tài liệu, điền thông tin. Chưa trừ credit cho tới khi giáo viên đồng ý. */
import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useEffect, useState } from "react";
import type { Lecture, Material } from "@lecture/design-system";
import { useCostConfirm } from "@/features/cost-confirm/use-cost-confirm";
import { screenPath } from "@/features/lecture-workspace/screens";
import { StepNav } from "@/features/lecture-workspace/StepNav";
import { usePacks } from "@/features/subject-packs/use-packs";
import { LectureBar } from "@/features/top-bar/LectureBar";
import { getEstimate, proposeOutline, quickCreate } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Button } from "@/ui";
import { DraftConflict } from "./DraftConflict";
import { MaterialsWorkspace } from "./MaterialsWorkspace";
import { MissingInputs } from "./MissingInputs";
import { hasUnreadPages, pageRangeProblem } from "./page-range";
import { readChosenPages } from "./read-chosen-pages";
import { useNewLesson } from "./use-new-lesson";

type NextStep = "outline" | "quick";

export function NewLecture() {
  const { token, refreshUser } = useAuth();
  const router = useRouter();
  const { packs } = usePacks();
  const lesson = useNewLesson(packs);
  const { material, pages } = lesson;
  const { busy: submitting, error, run } = lesson.submission;
  const { runPaid, costDialog } = useCostConfirm();
  const [reviewOutline, setReviewOutline] = useState(true);
  /** Phần còn thiếu vừa phát hiện khi đọc trang: dừng lại cho giáo viên xem đã. */
  const [newlyMissing, setNewlyMissing] = useState<string[]>([]);

  /** Nút giáo viên đã bấm trong lúc tài liệu còn đang đọc: đọc xong thì tự làm tiếp. */
  const [waiting, setWaiting] = useState<{ step: NextStep; materialId: string } | null>(null);
  /** ID tài liệu vừa đọc lỗi khi giáo viên bấm bước tiếp: nhắc bấm Đọc lại phía trên. */
  const [failedMaterialId, setFailedMaterialId] = useState<string | null>(null);

  const open = (lecture: Lecture) => router.push(screenPath(lecture.id, "slides"));

  /**
   * Lưu bài và đọc nốt các trang đã chọn. Trả null thì dừng lại, trong bốn trường hợp:
   * - Chưa có tài liệu. Các nút đã khóa sẵn lúc này nên không cần báo gì.
   * - Máy chủ còn đang đọc tài liệu: ghi lại bước vừa bấm để tự làm tiếp (`resumed`) khi đọc xong.
   * - Đọc tài liệu bị lỗi: báo giáo viên bấm Đọc lại ở phần tài liệu phía trên.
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
      missing = await lesson.recheckMissingInputs(lecture.id);
    }
    const unseen = missing.filter((item) => !alreadyShown.includes(item));
    setNewlyMissing(unseen);
    return unseen.length === 0 ? lecture : null;
  };

  const openAfterRun = (lecture: Lecture) => {
    refreshUser();
    open(lecture);
  };

  const submit = (resumed = false) =>
    run(async () => {
      const lecture = await prepare("outline", resumed);
      if (!lecture) return;
      const agreed = await runPaid({
        title: "Hết lượt đề xuất dàn ý miễn phí hôm nay",
        quote: async () => (await getEstimate(token, lecture.id)).outline_cost,
        start: (expected_cost) => proposeOutline(token, lecture.id, { expected_cost }),
      });
      if (agreed) openAfterRun(lecture);
    });

  const submitQuick = (resumed = false) =>
    run(async () => {
      const lecture = await prepare("quick", resumed);
      if (!lecture) return;
      const agreed = await runPaid({
        title: "Soạn slide luôn, không duyệt dàn ý",
        quote: async () => (await getEstimate(token, lecture.id)).slides_cost,
        start: () => quickCreate(token, lecture.id),
      });
      if (agreed) openAfterRun(lecture);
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
    // Đổi tài liệu khác thì đợi giáo viên bấm lại.
    if (!sameMaterial || readingStatus !== "ready") return;
    const steps = { outline: submit, quick: submitQuick };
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

  const paged = material !== null && material.page_count > 1;
  const canContinue =
    material !== null && !(paged && pageRangeProblem(pages, material.page_count));
  const barTitle = lesson.values.title.trim() || "Bài mới";

  const hasBanners = Boolean(
    error ||
      lesson.uploadError ||
      lesson.conflict ||
      lesson.saveError ||
      lesson.materialNotFound ||
      lesson.missingInputs.length > 0 ||
      waiting ||
      readingFailed ||
      newlyMissing.length > 0
  );

  return (
    <div className="flex flex-col lg:h-dvh">
      <LectureBar
        title={barTitle}
        nav={<StepNav lecture={null} current="materials" onSelect={() => {}} />}
      />
      <main className="lg:flex lg:min-h-0 lg:flex-1 lg:flex-col">
        {lesson.draftLoaded ? (
          <MaterialsWorkspace
            packs={packs}
            values={lesson.values}
            material={material}
            pages={pages}
            uploading={lesson.uploading}
            disabled={submitting}
            lostItemId={lesson.lostItemId}
            reviewOutline={reviewOutline}
            onChange={lesson.setValues}
            onFilesChange={lesson.upload}
            onCancelUpload={lesson.cancelUpload}
            onChooseMaterial={lesson.chooseMaterial}
            onMaterialUpdate={updateMaterial}
            onPagesChange={lesson.setPages}
            onLessonChange={lesson.setLesson}
            onReviewOutlineChange={setReviewOutline}
            banners={
              hasBanners ? (
                <>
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
                      Bài nháp dùng một tài liệu cũ không còn trong danh sách gần đây. Tài liệu vẫn
                      được giữ trong bài và thông tin bạn sửa vẫn được lưu. Bạn{" "}
                      <Link href={`/lectures/${lesson.draftId}`} className="underline">
                        mở bài
                      </Link>{" "}
                      để soạn tiếp, hoặc chọn file khác bên dưới.
                    </Alert>
                  )}
                  <MissingInputs items={lesson.missingInputs} />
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
                        {material.indexing_error ? `${material.indexing_error} ` : ""}Bạn bấm Đọc
                        lại ở phần tài liệu phía trên, đọc xong thì bấm lại Tạo slide.
                      </p>
                    </Alert>
                  )}
                  {newlyMissing.length > 0 && (
                    <Alert variant="warning" title="Đã đọc xong các trang bạn chọn">
                      Tài liệu còn thiếu: {newlyMissing.join(", ")}. Bạn bấm lại Tạo slide nếu vẫn
                      muốn đi tiếp.
                    </Alert>
                  )}
                </>
              ) : undefined
            }
            footerActions={
              <>
                <span className="text-xs text-fg-muted">
                  {lesson.isSaved
                    ? "Đã lưu"
                    : !material
                      ? "Chọn tài liệu để bắt đầu"
                      : ""}
                </span>
                <Button
                  type="button"
                  loading={submitting || lesson.uploading}
                  disabled={!canContinue}
                  onClick={() => (reviewOutline ? submit() : submitQuick())}
                >
                  Tạo slide
                </Button>
              </>
            }
          />
        ) : (
          <div className="mx-auto max-w-2xl p-6">
            {lesson.restoreError ? (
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
              <p className="text-sm text-fg-muted">Đang mở bản nháp...</p>
            )}
          </div>
        )}
        {costDialog}
      </main>
    </div>
  );
}
