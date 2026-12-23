"use client";

/** Chương trình của tôi: danh sách bên trên, bảng bài của chương trình đang mở bên dưới. */
import React, { useCallback, useEffect, useState } from "react";
import type { Curriculum, CurriculumDetail } from "@lecture/design-system";
import {
  createCurriculum,
  deleteCurriculum,
  getCurriculum,
  listCurricula,
  updateCurriculum,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { CurriculumImportForm, type CurriculumImport } from "./CurriculumImportForm";
import { CurriculumManager } from "./CurriculumManager";

export function CurriculaScreen() {
  const { token, refreshUser } = useAuth();
  const [curricula, setCurricula] = useState<Curriculum[]>([]);
  const [selected, setSelected] = useState<CurriculumDetail | null>(null);
  const { busy, error, run } = useAction();

  const load = useCallback(async () => setCurricula(await listCurricula(token)), [token]);

  useEffect(() => {
    run(load);
  }, [run, load]);

  const open = (id: string) => run(async () => setSelected(await getCurriculum(token, id)));

  const create = (input: CurriculumImport) =>
    run(async () => {
      setSelected(await createCurriculum(token, input));
      refreshUser();
      await load();
    });

  const approve = (curriculum: CurriculumDetail) =>
    run(async () => {
      const saved = await updateCurriculum(token, curriculum.id, {
        name: curriculum.name,
        subject_name: curriculum.subject_name,
        grade_level: curriculum.grade_level,
        lesson_structure: curriculum.lesson_structure,
        items: curriculum.items.map(({ curriculum_id, ...item }) => item),
        status: "ready",
        is_public: curriculum.is_public,
      });
      setSelected(saved);
      await load();
    });

  const remove = (curriculum: Curriculum) => {
    const warning =
      curriculum.status === "extracting"
        ? " AI đã bắt đầu tách bảng thì bạn không được trả lại credit hay lượt miễn phí."
        : "";
    if (!window.confirm(`Xóa chương trình "${curriculum.name}"?${warning}`)) return;
    run(async () => {
      await deleteCurriculum(token, curriculum.id);
      refreshUser();
      setSelected(null);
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
            <div key={curriculum.id} className="flex items-center gap-2">
              <Button type="button" variant="ghost" onClick={() => open(curriculum.id)}>
                {curriculum.name}
                {curriculum.status === "ready" && <Badge variant="success">Đang dùng được</Badge>}
              </Button>
              <Button type="button" variant="danger" size="sm" onClick={() => remove(curriculum)}>
                Xóa
              </Button>
            </div>
          ))}
          <CurriculumImportForm busy={busy} onSubmit={create} />
        </CardContent>
      </Card>

      {selected && (
        <CurriculumManager
          curriculum={selected}
          items={selected.items}
          onItemsChange={(items) => setSelected({ ...selected, items })}
          onApprove={() => approve(selected)}
        />
      )}
    </div>
  );
}
