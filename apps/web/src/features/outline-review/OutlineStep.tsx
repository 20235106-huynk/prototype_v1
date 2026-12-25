"use client";

/** Bước Dàn ý: nhờ AI đề xuất, sửa, lưu rồi duyệt để soạn slide. */
import React, { useState } from "react";
import type { Lecture, LectureEstimate } from "@lecture/design-system";
import { CostConfirmDialog } from "@/features/create-lecture/CostConfirmDialog";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { writingWholeLecture } from "@/features/lecture-workspace/writing";
import { ApiError, createSlides, getEstimate, proposeOutline, saveOutline } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button, Card, CardContent } from "@/ui";
import { dropMissingSources } from "./describe-sources";
import { newSection, OutlineReview } from "./OutlineReview";
import type { OutlineDraft } from "./use-outline-draft";

/** Cho giáo viên biết trước lần đề xuất này có mất credit không. */
function quotaNote(estimate: LectureEstimate | null): string {
  if (!estimate) return "";
  const left = estimate.daily_free_remaining.outline_runs;
  if (left > 0) return ` (còn ${left} lượt miễn phí hôm nay)`;
  return ` (${estimate.outline_cost} credit)`;
}

export function OutlineStep({
  state,
  lecture,
  draft,
}: {
  state: LectureState;
  lecture: Lecture;
  draft: OutlineDraft;
}) {
  const { token, user, refreshUser } = useAuth();
  const { sections } = draft;
  const { busy, error, run } = useAction();
  /** Số credit đang chờ giáo viên đồng ý, vì đã hết lượt đề xuất miễn phí hôm nay. */
  const [pendingCost, setPendingCost] = useState<number | null>(null);
  const aiBusy = lecture.active_run !== null;

  const save = async () => {
    try {
      const saved = await saveOutline(token, lecture.id, {
        content_version: draft.version,
        sections: dropMissingSources(sections, lecture.source_sections),
      });
      draft.saved(sections, saved);
      state.setLecture(saved);
    } catch (err) {
      // Tải bản mới để hiện hai lựa chọn; chữ đang sửa vẫn nằm trong bản nháp.
      if (err instanceof ApiError && err.conflict?.code === "version_conflict") {
        await state.reload();
      }
      throw err;
    }
  };

  const startProposal = async () => {
    await proposeOutline(token, lecture.id);
    refreshUser();
    await state.reload();
  };

  const propose = () =>
    run(async () => {
      // Hỏi lại máy chủ, vì lượt miễn phí có thể vừa dùng hết ở bài khác.
      const { outline_cost } = await getEstimate(token, lecture.id);
      if (outline_cost === 0) return startProposal();
      setPendingCost(outline_cost);
    });

  const confirmProposal = () => {
    setPendingCost(null);
    run(startProposal);
  };

  const startManualOutline = () =>
    draft.change([
      {
        ...newSection(Math.min(lecture.duration_minutes, 10)),
        title: "Phần 1: Mở đầu",
        activity: "opening",
      },
    ]);

  const approve = () => {
    const warning = "Cả bộ slide hiện tại sẽ được thay và tính phí lại. Bạn đồng ý?";
    if (lecture.deck && !window.confirm(warning)) return;
    run(async () => {
      await save();
      await createSlides(token, lecture.id);
      await state.reload();
      refreshUser();
    });
  };

  return (
    <div className="space-y-3">
      {error && <Alert variant="danger">{error}</Alert>}
      {lecture.outline_outdated && (
        <Alert variant="warning">
          Thông tin tiết dạy hoặc học liệu đã thay đổi sau lần lập dàn ý trước. Bạn nên xem lại
          hoặc đề xuất lại dàn ý.
        </Alert>
      )}
      {aiBusy && (
        <p className="text-sm text-fg-muted">Hệ thống đang làm việc, các nút AI tạm khóa.</p>
      )}
      {draft.conflicted && (
        <Alert variant="warning" title="Dàn ý đã được đổi ở nơi khác">
          <p>
            Trong lúc bạn sửa, dàn ý đã thay đổi (tab khác hoặc AI). Chữ bạn đang sửa vẫn
            còn ở dưới và chưa được lưu.
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button type="button" size="sm" onClick={draft.keep}>
              Giữ bản đang sửa
            </Button>
            <Button type="button" size="sm" variant="secondary" onClick={draft.discard}>
              Bỏ, xem bản mới
            </Button>
          </div>
        </Alert>
      )}
      {sections.length === 0 ? (
        <Card>
          <CardContent className="space-y-3">
            <p className="text-sm">
              Chưa có dàn ý. Đề xuất dàn ý miễn phí trong hạn mức ngày; tự viết dàn ý luôn miễn phí.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button type="button" loading={busy} disabled={aiBusy} onClick={propose}>
                Đề xuất dàn ý{quotaNote(state.estimate)}
              </Button>
              <Button type="button" variant="secondary" disabled={busy} onClick={startManualOutline}>
                Tự viết dàn ý
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : (
        <fieldset disabled={busy || writingWholeLecture(lecture)} className="space-y-3">
          <OutlineReview
            lecture={lecture}
            sections={sections}
            slideCost={state.estimate?.slides_cost ?? null}
            approveDisabled={aiBusy || draft.conflicted}
            onChange={draft.change}
            onApprove={approve}
          />
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="secondary"
              disabled={draft.conflicted || sections.some((section) => !section.title.trim())}
              onClick={() => run(save)}
            >
              Lưu dàn ý
            </Button>
            <Button type="button" variant="ghost" disabled={aiBusy} onClick={propose}>
              Đề xuất lại{quotaNote(state.estimate)}
            </Button>
            {draft.edited && (
              <Button type="button" variant="ghost" onClick={draft.discard}>
                Bỏ thay đổi chưa lưu
              </Button>
            )}
          </div>
        </fieldset>
      )}
      {pendingCost !== null && (
        <CostConfirmDialog
          title="Hết lượt đề xuất dàn ý miễn phí hôm nay"
          cost={pendingCost}
          balance={user?.credit_balance ?? 0}
          onConfirm={confirmProposal}
          onCancel={() => setPendingCost(null)}
        />
      )}
    </div>
  );
}
