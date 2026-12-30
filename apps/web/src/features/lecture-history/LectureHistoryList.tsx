"use client";

/** Danh sách bài giảng đã tạo, lọc nhanh theo tên bài hoặc môn học. */
import React, { useState } from "react";
import type { LectureStatus, LectureSummary } from "@lecture/design-system";
import { Badge, Button, Input } from "@/ui";
import { searchLectures } from "./lecture-search";

const STATUS_LABELS: Record<LectureStatus, string> = {
  draft: "Bản nháp",
  outline_ready: "Đã có dàn ý",
  slides_ready: "Đã có slide",
};

export interface LectureHistoryListProps {
  lectures: LectureSummary[];
  subjectName: (packId: string) => string;
  loading?: boolean;
  loadFailed?: boolean;
  deletingId?: string | null;
  onSelect: (lectureId: string) => void;
  onDelete: (lectureId: string) => void;
}

export function LectureHistoryList({
  lectures,
  subjectName,
  loading = false,
  loadFailed = false,
  deletingId = null,
  onSelect,
  onDelete,
}: LectureHistoryListProps) {
  const [query, setQuery] = useState("");
  const matches = searchLectures(lectures, query, subjectName);

  function confirmDelete(lecture: LectureSummary) {
    if (window.confirm(`Xóa bài "${lecture.title}"? Xóa rồi không lấy lại được.`)) {
      onDelete(lecture.id);
    }
  }

  return (
    <div className="space-y-2">
      <Input
        aria-label="Tìm bài giảng"
        placeholder="Tìm theo tên bài hoặc môn học"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      {loading && <p className="text-sm text-fg-muted">Đang tải…</p>}
      {!loading && lectures.length === 0 && !loadFailed && (
        <p className="text-sm text-fg-muted">Chưa có bài nào.</p>
      )}
      {!loading && lectures.length > 0 && matches.length === 0 && (
        <p className="text-sm text-fg-muted">Không tìm thấy bài nào khớp.</p>
      )}
      {matches.map((lecture) => {
        const meta = [subjectName(lecture.subject_pack), lecture.grade_level.trim()]
          .filter(Boolean)
          .join(" · ");
        const hasActiveRun = lecture.active_run !== null;
        const isDeleting = deletingId === lecture.id;
        return (
          <div key={lecture.id} className="flex items-center justify-between gap-2 rounded-lg border border-border p-1.5 hover:border-border-strong">
            <Button
              type="button"
              variant="ghost"
              className="h-auto justify-start text-left"
              onClick={() => onSelect(lecture.id)}
            >
              <span className="flex flex-col items-start">
                <span className="flex flex-wrap items-center gap-2">
                  <span>{lecture.title}</span>
                  <Badge>{STATUS_LABELS[lecture.status]}</Badge>
                  {lecture.has_video && <Badge variant="success">Có video</Badge>}
                  {lecture.active_run && <Badge variant="brand">Đang làm</Badge>}
                  {lecture.last_failed_run && (
                    <Badge variant="danger">Lần làm gần nhất bị lỗi</Badge>
                  )}
                </span>
                {meta && <span className="text-xs font-normal text-fg-muted">{meta}</span>}
              </span>
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              loading={isDeleting}
              disabled={hasActiveRun || deletingId !== null}
              title={hasActiveRun ? "Bài đang có lần chạy, chưa xóa được" : undefined}
              onClick={() => confirmDelete(lecture)}
            >
              Xóa
            </Button>
          </div>
        );
      })}
    </div>
  );
}
