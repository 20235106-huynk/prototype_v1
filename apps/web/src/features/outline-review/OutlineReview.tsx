"use client";

/** Giáo viên xem và sửa dàn ý trước khi trả credit để soạn slide (bước Duyệt dàn ý). */
import React from "react";
import type { Lecture, OutlineSection } from "@lecture/design-system";
import { Alert, Button, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { moveButtonId, OutlineSectionCard, titleInputId } from "./OutlineSectionCard";

export interface OutlineReviewProps {
  lecture: Lecture;
  sections: OutlineSection[];
  slideCost: number | null;
  approveDisabled: boolean;
  onChange: (sections: OutlineSection[]) => void;
  onApprove: () => void;
}

export function newSection(minutes: number): OutlineSection {
  return {
    title: "",
    activity: "knowledge",
    learning_goal: "",
    objectives: [],
    minutes,
    slide_count: null,
    source_section_ids: [],
  };
}

export function OutlineReview({
  lecture,
  sections,
  slideCost,
  approveDisabled,
  onChange,
  onApprove,
}: OutlineReviewProps) {
  const totalMinutes = sections.reduce((sum, section) => sum + section.minutes, 0);
  const covered = new Set(sections.flatMap((section) => section.objectives));
  const uncovered = lecture.objectives.filter((objective) => !covered.has(objective));
  const missingTitle = sections.some((section) => !section.title.trim());

  const update = (index: number, changes: Partial<OutlineSection>) =>
    onChange(sections.map((s, i) => (i === index ? { ...s, ...changes } : s)));

  const move = (from: number, to: number) => {
    const next = [...sections];
    next.splice(to, 0, ...next.splice(from, 1));
    onChange(next);
    // Nút ở đầu hoặc cuối danh sách bị khóa, khi đó chuyển sang nút chiều ngược lại.
    let direction: "up" | "down" = to < from ? "up" : "down";
    if (to === 0) direction = "down";
    if (to === sections.length - 1) direction = "up";
    setTimeout(() => document.getElementById(moveButtonId(to, direction))?.focus());
  };

  const remove = (index: number) => {
    onChange(sections.filter((_, i) => i !== index));
    // Để con trỏ ở nút Xóa của phần kế thì bấm Enter lần nữa là xóa nhầm.
    const neighbour = Math.min(index, sections.length - 2);
    setTimeout(() => document.getElementById(titleInputId(neighbour))?.focus());
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Duyệt dàn ý</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <ol className="space-y-3">
          {sections.map((section, index) => (
            <OutlineSectionCard
              key={index}
              section={section}
              index={index}
              count={sections.length}
              objectives={lecture.objectives}
              sources={lecture.source_sections}
              onChange={(changes) => update(index, changes)}
              onMove={(to) => move(index, to)}
              onRemove={() => remove(index)}
            />
          ))}
        </ol>
        <Button type="button" variant="secondary" onClick={() => onChange([...sections, newSection(5)])}>
          Thêm phần
        </Button>

        <p className="text-sm">
          Tổng thời gian: <strong>{totalMinutes} phút</strong> / tiết {lecture.duration_minutes} phút.
        </p>
        {totalMinutes !== lecture.duration_minutes && (
          <Alert variant="warning">
            Tổng {totalMinutes} phút, lệch với tiết {lecture.duration_minutes} phút.
          </Alert>
        )}
        {uncovered.length > 0 && (
          <Alert variant="warning" title="Yêu cầu cần đạt chưa có phần nào phụ trách">
            <ul className="list-disc pl-4">
              {uncovered.map((objective) => (
                <li key={objective}>{objective}</li>
              ))}
            </ul>
          </Alert>
        )}
        {missingTitle && <Alert variant="warning">Có phần chưa đặt tên.</Alert>}
        {lecture.deck && (
          <p className="text-sm text-fg-muted">
            Bài đã có slide. Soạn lại sẽ thay cả bộ slide hiện tại và tính phí lại.
          </p>
        )}
        <Button type="button" disabled={approveDisabled || missingTitle} onClick={onApprove}>
          Duyệt và soạn slide{slideCost !== null && ` (${slideCost} credit)`}
        </Button>
      </CardContent>
    </Card>
  );
}
