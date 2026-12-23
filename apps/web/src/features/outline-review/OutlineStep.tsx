"use client";

/** Bước Dàn ý: nhờ AI đề xuất, sửa, lưu rồi duyệt để soạn slide. */
import React, { useEffect, useState } from "react";
import type { Lecture, OutlineSection } from "@lecture/design-system";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { writingWholeLecture } from "@/features/lecture-workspace/writing";
import { createSlides, proposeOutline, saveOutline } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button, Card, CardContent } from "@/ui";
import { OutlineReview } from "./OutlineReview";

export function OutlineStep({ state, lecture }: { state: LectureState; lecture: Lecture }) {
  const { token, refreshUser } = useAuth();
  const [sections, setSections] = useState<OutlineSection[]>(lecture.outline ?? []);
  const { busy, error, run } = useAction();
  const aiBusy = lecture.active_run !== null;

  // Chỉ chép lại khi dàn ý trên máy chủ thật sự đổi, để không mất chữ đang sửa.
  const serverOutline = JSON.stringify(lecture.outline ?? []);
  useEffect(() => setSections(JSON.parse(serverOutline)), [serverOutline]);

  const save = () =>
    saveOutline(token, lecture.id, { content_version: lecture.content_version, sections });

  const propose = () =>
    run(async () => {
      await proposeOutline(token, lecture.id);
      await state.reload();
    });

  const startManualOutline = () => {
    setSections([
      {
        title: "Phần 1: Mở đầu",
        activity: "opening",
        learning_goal: "",
        objectives: [],
        minutes: Math.min(lecture.duration_minutes, 10),
        slide_count: null,
        source_section_ids: [],
      },
    ]);
  };

  const approve = () => {
    const warning = "Cả bộ slide hiện tại sẽ được thay và tính phí lại. Bạn đồng ý?";
    if (lecture.deck && !window.confirm(warning)) return;
    run(async () => {
      state.setLecture(await save());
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
      {sections.length === 0 ? (
        <Card>
          <CardContent className="space-y-3">
            <p className="text-sm">
              Chưa có dàn ý. Đề xuất dàn ý miễn phí trong hạn mức ngày; tự viết dàn ý luôn miễn phí.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button type="button" loading={busy} disabled={aiBusy} onClick={propose}>
                Đề xuất dàn ý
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
            sections={sections}
            lessonMinutes={lecture.duration_minutes}
            slideCost={state.estimate?.slides_cost ?? null}
            approveDisabled={aiBusy}
            onChange={setSections}
            onApprove={approve}
          />
          <div className="flex gap-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => run(async () => state.setLecture(await save()))}
            >
              Lưu dàn ý
            </Button>
            <Button type="button" variant="ghost" disabled={aiBusy} onClick={propose}>
              Đề xuất lại
            </Button>
          </div>
        </fieldset>
      )}
    </div>
  );
}
