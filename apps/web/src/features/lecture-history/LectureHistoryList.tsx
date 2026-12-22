"use client";

/** Danh sách bài giảng đã tạo, lọc nhanh theo tên bài hoặc môn học. */
import React, { useState } from "react";
import type { LectureSummary } from "@lecture/design-system";
import { Badge, Button, Input } from "@/ui";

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

  // TODO(PR-FE-09): Hỏi xác nhận trước khi xóa.
  // TODO(PR-FE-09): Hiện tên môn thay cho mã môn, và lọc theo tên môn.
  return (
    <div className="space-y-2">
      <Input
        aria-label="Tìm bài giảng"
        placeholder="Tìm theo tên bài hoặc môn học"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      {matches.map((lecture) => {
        const running =
          lecture.job !== null &&
          !["completed", "failed", "cancelled"].includes(lecture.job.status);
        return (
          <div key={lecture.id} className="flex items-center justify-between gap-2">
            <Button type="button" variant="ghost" onClick={() => onSelect(lecture.id)}>
              {lecture.title}
              <Badge>{lecture.subject_pack}</Badge>
            </Button>
            <Button
              type="button"
              variant="danger"
              size="sm"
              disabled={running}
              onClick={() => onDelete(lecture.id)}
            >
              Xóa
            </Button>
          </div>
        );
      })}
    </div>
  );
}
