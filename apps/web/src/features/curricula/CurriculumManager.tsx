"use client";

/** Chương trình đang mở: xem lại bảng AI tách ra, sửa và duyệt. */
import React from "react";
import type { CurriculumDetail } from "@lecture/design-system";
import { updateCurriculum } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, FieldLabel, Input } from "@/ui";
import { CurriculumTable } from "./CurriculumTable";
import { draftProblem, toPayload } from "./table-draft";
import { useTableDraft } from "./use-table-draft";

export function CurriculumManager({
  curriculum,
  onSaved,
}: {
  curriculum: CurriculumDetail;
  onSaved: (saved: CurriculumDetail) => void;
}) {
  const { token, user } = useAuth();
  const { draft, dirty, restored, outdated, change, discard } = useTableDraft(
    `${user?.id}:${curriculum.id}`,
    curriculum
  );
  const { busy, error, run } = useAction();
  const extracting = curriculum.status === "extracting";
  const ready = curriculum.status === "ready";
  const editable = curriculum.user_id === user?.id || user?.role === "admin";

  const save = (status: "draft" | "ready") =>
    run(async () => {
      const problem = draftProblem(draft, status);
      if (problem) throw new Error(problem);
      const saved = await updateCurriculum(token, curriculum.id, toPayload(draft, curriculum, status));
      discard();
      onSaved(saved);
    });

  return (
    <Card>
      <CardHeader>
        <CardTitle>{curriculum.name}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {extracting && (
          <p role="status" className="text-sm">
            AI đang tách bảng. Bạn đợi một lát, bảng sẽ tự hiện ra.
          </p>
        )}
        {curriculum.status === "failed" && (
          <Alert variant="danger" title="Chưa tách được bảng">
            {curriculum.error_message} Bạn vẫn nhập tay được ngay bên dưới bằng nút Thêm dòng.
          </Alert>
        )}
        {!editable && (
          <p className="text-sm text-fg-muted">
            Đây là chương trình dùng chung, bạn chỉ chọn bài được khi soạn.
          </p>
        )}
        {restored && (
          <Alert variant="warning" title="Đã giữ lại phần bạn sửa chưa lưu">
            {outdated && "Chương trình đã được lưu ở nơi khác sau đó, bấm lưu sẽ đè lên. "}
            <button type="button" className="underline" onClick={discard}>
              Bỏ phần sửa này
            </button>
          </Alert>
        )}
        {!extracting && (
          <fieldset disabled={busy || !editable} className="space-y-3">
            <div className="grid gap-3 md:grid-cols-3">
              <div>
                <FieldLabel htmlFor="edit-name">Tên chương trình</FieldLabel>
                <Input
                  id="edit-name"
                  maxLength={200}
                  value={draft.name}
                  onChange={(e) => change({ ...draft, name: e.target.value })}
                />
              </div>
              <div>
                <FieldLabel htmlFor="edit-subject">Môn</FieldLabel>
                <Input
                  id="edit-subject"
                  maxLength={140}
                  value={draft.subjectName}
                  onChange={(e) => change({ ...draft, subjectName: e.target.value })}
                />
              </div>
              <div>
                <FieldLabel htmlFor="edit-grade">Lớp</FieldLabel>
                <Input
                  id="edit-grade"
                  maxLength={80}
                  value={draft.gradeLevel}
                  onChange={(e) => change({ ...draft, gradeLevel: e.target.value })}
                />
              </div>
            </div>
            <CurriculumTable rows={draft.rows} onChange={(rows) => change({ ...draft, rows })} />
          </fieldset>
        )}
        {error && <Alert variant="danger">{error}</Alert>}
        {!extracting && editable && (
          <div className="flex flex-wrap items-center gap-3">
            {ready ? (
              <Button type="button" loading={busy} disabled={!dirty} onClick={() => save("ready")}>
                Lưu thay đổi
              </Button>
            ) : (
              <>
                <Button type="button" loading={busy} onClick={() => save("ready")}>
                  Dùng chương trình này
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  disabled={busy || !dirty}
                  onClick={() => save("draft")}
                >
                  Lưu nháp
                </Button>
              </>
            )}
            <p role="status" className="text-sm text-fg-muted">
              {dirty ? "Có thay đổi chưa lưu." : ready && "Đang dùng được khi tạo bài."}
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
