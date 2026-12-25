"use client";

/** Tiến độ của lần AI đang chạy, dùng chung cho mọi loại việc. */
import React from "react";
import type { AgentTraceEntry, LectureRun, RunKind } from "@lecture/design-system";
import type { ConnectionState } from "@/lib/api";
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Progress } from "@/ui";
import { cancelQuestion, typicalTimeText } from "./run-messages";

const KIND_TITLES: Record<RunKind, string> = {
  outline: "Đang đề xuất dàn ý",
  slides: "Đang soạn slide",
  slide_rewrite: "Đang soạn lại một slide",
  image: "Đang tạo hình",
  narration: "Đang viết lời đọc",
  video: "Đang làm video",
};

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

export function JobProgressPanel({
  run,
  typicalSeconds,
  message,
  planText,
  agentEvents,
  connection,
  cancelling,
  onReconnect,
  onSignIn,
  onCancel,
}: {
  run: LectureRun;
  typicalSeconds: number | null;
  message: string;
  planText: string;
  agentEvents: AgentTraceEntry[];
  connection: ConnectionState;
  cancelling: boolean;
  onReconnect: () => void;
  onSignIn: () => void;
  onCancel: () => void;
}) {
  const traceList = agentEvents.length > 0 ? agentEvents : run.agent_trace || [];

  function confirmCancel() {
    if (window.confirm(cancelQuestion(run))) onCancel();
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{KIND_TITLES[run.kind]}</CardTitle>
        <div className="flex items-center gap-2">
          <Badge variant="brand">{run.progress}%</Badge>
          <Button
            type="button"
            variant="danger"
            size="sm"
            loading={cancelling}
            onClick={confirmCancel}
          >
            {cancelling ? "Đang dừng..." : "Dừng"}
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <Progress value={run.progress} label={KIND_TITLES[run.kind]} />
        <p className="text-sm text-fg-muted">
          {message || "Bạn có thể đóng trang, mở lại vẫn thấy tiến độ."}
        </p>
        {typicalSeconds !== null && (
          <p className="text-sm text-fg-muted">{typicalTimeText(typicalSeconds)}</p>
        )}

        {connection === "reconnecting" && (
          <p role="status" className="text-sm text-fg-muted">
            Mạng chập chờn, đang kết nối lại...
          </p>
        )}
        {connection === "lost" && (
          <Alert variant="warning" title="Chưa xem được tiến độ">
            <p>Không nối lại được. Việc đang làm trên máy chủ không bị ảnh hưởng.</p>
            <Button type="button" size="sm" className="mt-2" onClick={onReconnect}>
              Thử lại
            </Button>
          </Alert>
        )}
        {connection === "gone" && (
          <Alert variant="warning" title="Không mở được bài giảng">
            Bài giảng không còn hoặc bạn không có quyền xem.
          </Alert>
        )}
        {connection === "expired" && (
          <Alert variant="warning" title="Bạn đã đăng xuất hoặc đổi tài khoản ở tab khác">
            <p>
              Đăng nhập lại đúng tài khoản ở tab kia rồi bấm Thử lại, chữ chưa lưu ở đây vẫn còn. Việc
              đang làm trên máy chủ không bị ảnh hưởng.
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button type="button" size="sm" onClick={onReconnect}>
                Thử lại
              </Button>
              <Button type="button" size="sm" variant="secondary" onClick={onSignIn}>
                Bỏ chữ chưa lưu và đăng nhập ở đây
              </Button>
            </div>
          </Alert>
        )}

        <div className="grid gap-4 lg:grid-cols-2">
          {traceList.length > 0 && (
            <div className="rounded-xl border border-border bg-canvas-subtle p-4">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-fg-secondary">
                  Các bước đang làm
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
            <pre className="max-h-64 overflow-y-auto whitespace-pre-wrap rounded-xl border border-border bg-canvas-subtle p-4 font-sans text-xs">
              {planText}
            </pre>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
