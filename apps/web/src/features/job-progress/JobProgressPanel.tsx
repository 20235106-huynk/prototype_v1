"use client";

import React from "react";
import type {
  AgentTraceEntry,
  LectureJob,
  Material,
} from "@lecture/design-system";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Progress,
} from "@/ui";

// TODO(PR-FE-11): Các chặng phải đổi theo kind của lần chạy, không cố định cho luồng video.
const STAGES: Array<{ key: string; label: string; minProgress: number }> = [
  { key: "planning", label: "Soạn nội dung", minProgress: 10 },
  { key: "generating_images", label: "Tạo hình ảnh", minProgress: 50 },
  { key: "rendering_slides", label: "Dựng slide", minProgress: 65 },
  { key: "synthesizing_audio", label: "Đọc lời giảng", minProgress: 80 },
  { key: "assembling_video", label: "Xuất video", minProgress: 90 },
  { key: "completed", label: "Hoàn tất", minProgress: 100 },
];

const AGENT_LABELS: Record<string, string> = {
  CurriculumArchitect: "Lên dàn ý",
  SubjectTeacher: "Soạn slide",
  PedagogicalCritic: "Kiểm tra chéo",
};

function agentBadgeVariant(agent: string): "brand" | "accent" | "success" | "neutral" {
  if (agent === "CurriculumArchitect") return "brand";
  if (agent === "SubjectTeacher") return "accent";
  if (agent === "PedagogicalCritic") return "success";
  return "neutral";
}

// TODO(PR-FE-02): Hiện dòng "Mạng chập chờn, đang kết nối lại..." khi đang nối lại SSE.
// TODO(PR-FE-11): Dùng chung cho mọi kind: thời gian dự kiến khi đủ dữ liệu, nút Dừng kèm số
//   credit được hoàn.
export function JobProgressPanel({
  job,
  material,
  statusMessage,
  streamedPlan,
  agentEvents,
}: {
  job: LectureJob | null;
  material: Material | null;
  statusMessage: string;
  streamedPlan: string;
  agentEvents: AgentTraceEntry[];
}) {
  const progress = job?.progress ?? 5;
  const planText = job?.lesson_plan_md || streamedPlan;
  const traceList =
    agentEvents.length > 0 ? agentEvents : job?.agent_trace || [];

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Tiến độ xử lý</CardTitle>
          <CardDescription>
            {statusMessage || "Đang nhận cập nhật trực tiếp từ máy chủ..."}
          </CardDescription>
        </div>
        {job && (
          <Badge
            variant={
              job.status === "completed"
                ? "success"
                : job.status === "failed"
                  ? "danger"
                  : "brand"
            }
          >
            {job.progress}%
          </Badge>
        )}
      </CardHeader>

      <CardContent className="space-y-5">
        <Progress value={progress} label="Tiến độ tạo bài giảng" />

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-6">
          {STAGES.map((stage) => {
            const reached = progress >= stage.minProgress;
            return (
              <div
                key={stage.key}
                className={`rounded-xl border px-3 py-2 text-xs transition-colors ${
                  reached
                    ? "border-brand/40 bg-brand-subtle font-medium text-brand-text"
                    : "border-border bg-canvas-subtle text-fg-muted"
                }`}
              >
                {stage.label}
              </div>
            );
          })}
        </div>

        {material && (
          <div className="flex flex-wrap items-center gap-2 text-xs text-fg-muted">
            <span>Tài liệu:</span>
            <Badge variant="neutral">{material.filename}</Badge>
            <Badge variant="neutral">{material.page_count} trang</Badge>
            <Badge variant="neutral">{material.section_count} mục</Badge>
            <Badge variant="neutral">{material.char_count.toLocaleString()} ký tự</Badge>
            {material.ocr_used && <Badge variant="accent">Đã quét OCR</Badge>}
          </div>
        )}

        <div className="grid gap-4 lg:grid-cols-2">
          {traceList.length > 0 && (
            <div className="rounded-xl border border-border bg-canvas-subtle p-4">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-fg-secondary">
                  Các bước biên soạn &amp; đối chiếu nguồn
                </h3>
                <Badge variant="neutral">{traceList.length} bước</Badge>
              </div>
              <ul className="max-h-64 space-y-2 overflow-y-auto pr-1 text-xs">
                {traceList.map((entry, i) => (
                  <li
                    key={i}
                    className="flex flex-col gap-1 rounded-lg border border-border bg-surface p-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant={agentBadgeVariant(entry.agent)}>
                        {AGENT_LABELS[entry.agent] || entry.agent}
                      </Badge>
                      {typeof entry.score === "number" && (
                        <Badge variant="success">{entry.score.toFixed(1)}/10</Badge>
                      )}
                    </div>
                    <p className="leading-relaxed text-fg-secondary">{entry.detail}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {planText && (
            <div
              className={`rounded-xl border border-border bg-canvas-subtle p-4 ${
                traceList.length === 0 ? "lg:col-span-2" : ""
              }`}
            >
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-fg-secondary">
                  Dàn ý bài giảng
                </h3>
              </div>
              <pre className="max-h-64 overflow-y-auto whitespace-pre-wrap font-sans text-xs leading-relaxed text-fg">
                {planText}
              </pre>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
