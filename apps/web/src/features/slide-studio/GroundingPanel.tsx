"use client";

/** Cho giáo viên biết slide có ý nào cần kiểm tra lại với tài liệu gốc. */
import React from "react";
import type { SlideTrustInfo } from "@lecture/design-system";
import { Alert, Button } from "@/ui";

export interface GroundingPanelProps {
  trust: SlideTrustInfo;
  onMarkReviewed: () => void;
}

export function GroundingPanel({ trust, onMarkReviewed }: GroundingPanelProps) {
  // Slide đã đối chiếu đạt, slide do giáo viên tự thêm ("manual"), hoặc đã bấm xác nhận thì ẩn.
  // Sửa chữ (teacher_edited) không tắt cảnh báo; chỉ nút "Tôi đã kiểm tra" mới tắt.
  if (
    trust.grounding_status === "grounded" ||
    trust.grounding_status === "manual" ||
    trust.teacher_reviewed
  ) {
    return null;
  }

  // TODO(PR-FE-12): Hiện đoạn gốc trong tài liệu bên cạnh từng ý để giáo viên đối chiếu.
  return (
    <Alert variant="warning" title="Cần kiểm tra">
      <ul className="list-disc pl-4">
        {trust.grounding_issues.map((issue, index) => (
          <li key={index}>{issue}</li>
        ))}
      </ul>
      <Button type="button" variant="secondary" size="sm" onClick={onMarkReviewed}>
        Tôi đã kiểm tra
      </Button>
    </Alert>
  );
}
