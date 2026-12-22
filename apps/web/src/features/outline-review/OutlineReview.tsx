"use client";

/** Giáo viên xem và sửa dàn ý trước khi trả credit để soạn slide (bước Duyệt dàn ý). */
import React from "react";
import type { OutlineSection } from "@lecture/design-system";
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, Input } from "@/ui";

export interface OutlineReviewProps {
  sections: OutlineSection[];
  lessonMinutes: number;
  slideCost: number;
  onChange: (sections: OutlineSection[]) => void;
  onApprove: () => void;
}

export function OutlineReview({
  sections,
  lessonMinutes,
  slideCost,
  onChange,
  onApprove,
}: OutlineReviewProps) {
  const totalMinutes = sections.reduce((sum, section) => sum + section.minutes, 0);

  function renameSection(index: number, title: string) {
    onChange(sections.map((s, i) => (i === index ? { ...s, title } : s)));
  }

  // TODO(PR-FE-11): Thêm, xóa, đổi thứ tự phần; sửa số phút và mục tiêu của từng phần.
  // TODO(PR-FE-11): Hiện trang nguồn từng phần và yêu cầu cần đạt chưa có phần nào phụ trách.
  return (
    <Card>
      <CardHeader>
        <CardTitle>Duyệt dàn ý</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {sections.map((section, index) => (
          <div key={index} className="flex items-center gap-3">
            <Input value={section.title} onChange={(e) => renameSection(index, e.target.value)} />
            <span className="shrink-0 text-xs text-fg-muted">{section.minutes} phút</span>
          </div>
        ))}
        {totalMinutes !== lessonMinutes && (
          <Alert variant="warning">
            Tổng {totalMinutes} phút, lệch với tiết {lessonMinutes} phút.
          </Alert>
        )}
        {/* TODO(PR-FE-11): Nếu bài đã có slide, cảnh báo slide sẽ được thay trước khi soạn lại.
            */}
        <Button type="button" onClick={onApprove}>
          Duyệt và soạn slide ({slideCost} credits)
        </Button>
      </CardContent>
    </Card>
  );
}
