"use client";

/** Cho giáo viên biết slide có ý nào cần kiểm tra lại với tài liệu gốc. */
import React, { useState } from "react";
import type { SlideSource, SlideTrustInfo } from "@lecture/design-system";
import { errorMessage, getSlideSources } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Button } from "@/ui";

export interface GroundingPanelProps {
  lectureId: string;
  slideId: string;
  trust: SlideTrustInfo;
  onMarkReviewed: () => void;
}

function formatPages(start: number | null, end: number | null): string | null {
  if (start === null) return null;
  if (end === null || end === start) return `Trang ${start}`;
  return `Trang ${start}–${end}`;
}

export function GroundingPanel({
  lectureId,
  slideId,
  trust,
  onMarkReviewed,
}: GroundingPanelProps) {
  const { token } = useAuth();
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sources, setSources] = useState<SlideSource[] | null>(null);

  // Slide đã đối chiếu đạt, slide do giáo viên tự thêm ("manual"), hoặc đã bấm xác nhận thì ẩn.
  // Sửa chữ (teacher_edited) không tắt cảnh báo; chỉ nút "Tôi đã kiểm tra" mới tắt.
  if (
    trust.grounding_status === "grounded" ||
    trust.grounding_status === "manual" ||
    trust.teacher_reviewed
  ) {
    return null;
  }

  const toggleSources = async () => {
    if (open) {
      setOpen(false);
      return;
    }
    setOpen(true);
    if (sources !== null || loading) return;
    setLoading(true);
    setError(null);
    try {
      setSources(await getSlideSources(token, lectureId, slideId));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Alert variant="warning" title="Cần kiểm tra">
      <ul className="list-disc pl-4">
        {trust.grounding_issues.map((issue, index) => (
          <li key={index}>{issue}</li>
        ))}
      </ul>
      <div className="mt-2 flex flex-wrap gap-2">
        <Button type="button" variant="secondary" size="sm" onClick={onMarkReviewed}>
          Tôi đã kiểm tra
        </Button>
        <Button type="button" variant="outline" size="sm" onClick={() => void toggleSources()}>
          {open ? "Ẩn đoạn gốc" : "Xem đoạn gốc"}
        </Button>
      </div>
      {open && (
        <div className="mt-3 space-y-2 border-t border-border pt-2 text-xs">
          {loading && <p className="text-fg-muted">Đang tải đoạn gốc…</p>}
          {error && <p className="text-danger">{error}</p>}
          {!loading && !error && sources?.length === 0 && (
            <p className="text-fg-muted">Không tìm thấy đoạn gốc cho slide này.</p>
          )}
          {sources?.map((source, index) => {
            const pages = formatPages(source.page_start, source.page_end);
            return (
              <div
                key={`${source.section_code}-${index}`}
                className="space-y-1 rounded-lg bg-surface p-2"
              >
                <div className="flex flex-wrap items-baseline justify-between gap-2 font-medium">
                  <span>{source.heading}</span>
                  {pages && <span className="text-fg-muted">{pages}</span>}
                </div>
                <p className="whitespace-pre-wrap text-fg-muted">{source.content}</p>
              </div>
            );
          })}
        </div>
      )}
    </Alert>
  );
}
