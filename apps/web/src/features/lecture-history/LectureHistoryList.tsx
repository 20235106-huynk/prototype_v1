"use client";

/** Danh sách bài giảng đã tạo, lọc nhanh theo tên bài hoặc môn học. */
import React, { useState } from "react";
import type { LectureStatus, LectureSummary } from "@lecture/design-system";
import { Badge, Button, Input } from "@/ui";

const STATUS_LABELS: Record<LectureStatus, string> = {
  draft: "Bản nháp",
  outline_ready: "Đã có dàn ý",
  slides_ready: "Đã có slide",
};

export interface LectureHistoryListProps {
  lectures: LectureSummary[];
  onSelect: (lectureId: string) => void;
  onDelete: (lectureId: string) => void;
}

export function LectureHistoryList({ lectures, onSelect, onDelete }: LectureHistoryListProps) {
  const [query, setQuery] = useState("");
  const keyword = query.trim().toLowerCase();
  const matches = lectures.filter((lecture) =>
    `${lecture.title} ${lecture.subject_pack}`.toLowerCase().includes(keyword)
  );

  function confirmDelete(lecture: LectureSummary) {
    if (window.confirm(`Xóa bài "${lecture.title}"? Xóa rồi không lấy lại được.`)) {
      onDelete(lecture.id);
    }
  }

  // TODO(PR-FE-09): Hiện tên môn và lọc theo tên môn (hiện đang lọc theo mã môn).
  return (
    <div className="space-y-2">
      <Input
        aria-label="Tìm bài giảng"
        placeholder="Tìm theo tên bài hoặc môn học"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      {matches.length === 0 && <p className="text-sm text-fg-muted">Chưa có bài nào.</p>}
      {matches.map((lecture) => (
        <div key={lecture.id} className="flex items-center justify-between gap-2">
          <Button type="button" variant="ghost" onClick={() => onSelect(lecture.id)}>
            {lecture.title}
            <Badge>{STATUS_LABELS[lecture.status]}</Badge>
            {lecture.has_video && <Badge variant="success">Có video</Badge>}
            {lecture.active_run && <Badge variant="brand">Đang làm</Badge>}
            {lecture.last_failed_run && <Badge variant="danger">Lần làm gần nhất bị lỗi</Badge>}
          </Button>
          <Button
            type="button"
            variant="danger"
            size="sm"
            disabled={lecture.active_run !== null}
            onClick={() => confirmDelete(lecture)}
          >
            Xóa
          </Button>
        </div>
      ))}
    </div>
  );
}
