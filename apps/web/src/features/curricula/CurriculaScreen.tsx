"use client";

/** Chương trình của tôi: danh sách bên trên, bảng bài của chương trình đang mở bên dưới. */
import React, { useCallback, useEffect, useState } from "react";
import type {
  CreateCurriculumPayload,
  Curriculum,
  CurriculumDetail,
  CurriculumStatus,
} from "@lecture/design-system";
import { CostConfirmDialog } from "@/features/create-lecture/CostConfirmDialog";
import {
  createCurriculum,
  deleteCurriculum,
  getCurriculum,
  getExtractionQuota,
  listCurricula,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { CurriculumImportForm } from "./CurriculumImportForm";
import { CurriculumManager } from "./CurriculumManager";
import { useExtractionPolling } from "./use-extraction-polling";
import { keepDraft } from "./use-table-draft";

const STATUS_BADGES: Record<
  CurriculumStatus,
  { label: string; variant: "success" | "neutral" | "warning" | "danger" }
> = {
  ready: { label: "Đang dùng được", variant: "success" },
  draft: { label: "Chưa duyệt", variant: "neutral" },
  extracting: { label: "Đang tách bảng", variant: "warning" },
  failed: { label: "Tách lỗi", variant: "danger" },
};

export function CurriculaScreen() {
  const { token, user, refreshUser } = useAuth();
  const [curricula, setCurricula] = useState<Curriculum[]>([]);
  const [selected, setSelected] = useState<CurriculumDetail | null>(null);
  /** Lần nạp tốn credit đang chờ giáo viên đồng ý. */
  const [pending, setPending] = useState<CreateCurriculumPayload | null>(null);
  /** Đổi để form nạp trống lại sau khi nạp xong. */
  const [formKey, setFormKey] = useState(0);
  const { busy, error, run } = useAction();

  const load = useCallback(async () => setCurricula(await listCurricula(token)), [token]);

  useEffect(() => {
    run(load);
  }, [run, load]);

  const pollProblem = useExtractionPolling(
    selected?.status === "extracting" ? selected.id : null,
    (finished) => {
      setSelected(finished);
      // Tách lỗi thì được hoàn credit.
      refreshUser();
      run(load);
    }
  );

  const open = (id: string) => run(async () => setSelected(await getCurriculum(token, id)));

  const create = async (input: CreateCurriculumPayload) => {
    setSelected(await createCurriculum(token, input));
    setFormKey((key) => key + 1);
    refreshUser();
    await load();
  };

  /** Hết lượt miễn phí thì hỏi trước; máy chủ từ chối nếu phí khác số đã đồng ý. */
  const submit = (input: CreateCurriculumPayload) =>
    run(async () => {
      if (!input.file && !input.pasted_text) return create(input);
      const { cost } = await getExtractionQuota(token);
      const agreed = { ...input, expected_cost: cost };
      if (cost === 0) return create(agreed);
      setPending(agreed);
    });

  const confirmCharge = () => {
    if (!pending) return;
    setPending(null);
    run(() => create(pending));
  };

  const saved = (curriculum: CurriculumDetail) => {
    setSelected(curriculum);
    run(load);
  };

  const remove = (curriculum: Curriculum) => {
    const warning =
      curriculum.status === "extracting"
        ? " AI đã bắt đầu tách bảng thì bạn không được trả lại credit hay lượt miễn phí."
        : "";
    if (!window.confirm(`Xóa chương trình "${curriculum.name}"?${warning}`)) return;
    run(async () => {
      await deleteCurriculum(token, curriculum.id);
      keepDraft(`${user?.id}:${curriculum.id}`, null);
      refreshUser();
      if (selected?.id === curriculum.id) setSelected(null);
      await load();
    });
  };

  return (
    <div className="space-y-5">
      {error && <Alert variant="danger">{error}</Alert>}
      <Card>
        <CardHeader>
          <CardTitle>Chương trình của tôi</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {curricula.map((curriculum) => (
            <div key={curriculum.id} className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="ghost"
                aria-current={selected?.id === curriculum.id}
                onClick={() => open(curriculum.id)}
              >
                {curriculum.name}
                <Badge variant={STATUS_BADGES[curriculum.status].variant}>
                  {STATUS_BADGES[curriculum.status].label}
                </Badge>
              </Button>
              {(curriculum.user_id === user?.id || user?.role === "admin") && (
                <Button
                  type="button"
                  variant="danger"
                  size="sm"
                  aria-label={`Xóa chương trình ${curriculum.name}`}
                  onClick={() => remove(curriculum)}
                >
                  Xóa
                </Button>
              )}
            </div>
          ))}
          <CurriculumImportForm key={formKey} busy={busy} onSubmit={submit} />
        </CardContent>
      </Card>

      {pollProblem && (
        <Alert variant="warning" title="Chưa hỏi được trạng thái tách bảng">
          {pollProblem}
        </Alert>
      )}
      {selected && <CurriculumManager key={selected.id} curriculum={selected} onSaved={saved} />}
      {pending && (
        <CostConfirmDialog
          title="Hết lượt tách bảng miễn phí hôm nay"
          cost={pending.expected_cost ?? 0}
          balance={user?.credit_balance ?? 0}
          onConfirm={confirmCharge}
          onCancel={() => setPending(null)}
        />
      )}
    </div>
  );
}
