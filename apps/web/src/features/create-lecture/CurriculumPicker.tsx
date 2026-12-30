"use client";

/** Ô chọn chương trình và bài ở bước Chuẩn bị. Chọn xong điền sẵn, các ô vẫn sửa được. */
import Link from "next/link";
import React, { useEffect, useState } from "react";
import type { CurriculumItem, Material } from "@lecture/design-system";
import { Alert, Button, FieldLabel, Select } from "@/ui";
import { planFill, samePages, type FillPlan } from "./curriculum-fill";
import type { LessonValues } from "./lesson-values";
import { applyDurationChange } from "./pack-choices";
import type { PageSelection } from "./page-range";
import { useCurricula } from "./use-curricula";

interface LastFill {
  itemId: string;
  /** Tài liệu và khoảng trang lúc chọn bài. */
  materialId: string | undefined;
  pages: PageSelection;
  plan: FillPlan;
}

export function CurriculumPicker({
  values,
  onChange,
  material,
  pages,
  onPagesChange,
  onLessonChange,
  lostItemId,
}: {
  values: LessonValues;
  onChange: (values: LessonValues) => void;
  material: Material | null;
  pages: PageSelection;
  onPagesChange: (pages: PageSelection) => void;
  /** Bài đang chọn, để gợi ý trang nguồn khi đổi tài liệu. */
  onLessonChange: (item: CurriculumItem | null) => void;
  /** Bài mà lần lưu vừa rồi không gắn được, vì chương trình đã bị xóa hoặc không còn dùng được. */
  lostItemId: string | null;
}) {
  const itemId = values.curriculumItemId;
  const { curricula, details, chosen, searching, missing, error, openCurriculum } = useCurricula(
    itemId,
    values.curriculumId
  );
  const [pickedId, setPickedId] = useState<string | null>(null);
  /** Lần chọn bài vừa rồi, còn điều phải hỏi hoặc báo giáo viên. */
  const [lastFill, setLastFill] = useState<LastFill | null>(null);
  const curriculumId = pickedId ?? values.curriculumId ?? "";
  const items = details[curriculumId]?.items.filter((item) => item.lesson_title.trim()) ?? [];
  const chosenItem = chosen?.item ?? null;

  useEffect(() => onLessonChange(chosenItem), [chosenItem, onLessonChange]);

  const fill = lastFill?.itemId === itemId ? lastFill : null;
  // Câu hỏi và lời báo về khoảng trang chỉ đúng với tài liệu lúc chọn bài.
  const sameMaterial = fill !== null && fill.materialId === material?.id;
  const pagesToAsk = sameMaterial ? fill.plan.conflicts.pages : null;
  const toReplace = [...(fill?.plan.conflicts.labels ?? []), ...(pagesToAsk ? ["Khoảng trang"] : [])];
  const keptOldPages = sameMaterial && fill.plan.keepsOldPages && samePages(fill.pages, pages);

  const unlink = () => {
    setLastFill(null);
    onChange({ ...values, curriculumItemId: null, curriculumId: null });
  };

  const chooseCurriculum = (id: string) => {
    setPickedId(id);
    // Đổi sang chương trình khác thì giữ liên kết cũ tới khi chọn bài mới, để còn biết ô nào do
    // bài cũ điền.
    if (id) openCurriculum(id);
    else unlink();
  };

  const chooseLesson = (id: string) => {
    const item = items.find((i) => i.id === id);
    if (!item) return unlink();
    const plan = planFill(
      values,
      { item, gradeLevel: details[curriculumId].grade_level },
      chosen,
      material && { pageCount: material.page_count, pages }
    );
    const merged = { ...values, ...plan.values, curriculumItemId: id, curriculumId };
    onChange(
      plan.values.durationMinutes !== undefined
        ? applyDurationChange(merged, plan.values.durationMinutes)
        : merged
    );
    if (plan.pages) onPagesChange(plan.pages);
    setLastFill({ itemId: id, materialId: material?.id, pages, plan });
  };

  const replaceMine = () => {
    if (!fill) return;
    const merged = { ...values, ...fill.plan.conflicts.values };
    onChange(
      fill.plan.conflicts.values.durationMinutes !== undefined
        ? applyDurationChange(merged, fill.plan.conflicts.values.durationMinutes)
        : merged
    );
    if (pagesToAsk) onPagesChange(pagesToAsk);
    setLastFill(null);
  };

  if (curricula?.length === 0 && !itemId) {
    return (
      <p className="text-sm text-fg-muted">
        <Link href="/curricula" className="underline">
          Nạp chương trình dạy
        </Link>
      </p>
    );
  }

  return (
    <div className="space-y-3">
      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <FieldLabel htmlFor="curriculum">Chương trình dạy</FieldLabel>
          <Select
            id="curriculum"
            value={curriculumId}
            disabled={searching}
            onChange={(e) => chooseCurriculum(e.target.value)}
          >
            <option value="">Không chọn, tự nhập</option>
            {curricula?.map((curriculum) => (
              <option key={curriculum.id} value={curriculum.id}>
                {curriculum.name}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <FieldLabel htmlFor="curriculum-lesson">Bài trong chương trình</FieldLabel>
          <Select
            id="curriculum-lesson"
            value={chosen?.item.curriculum_id === curriculumId ? chosen.item.id : ""}
            disabled={!curriculumId || searching}
            onChange={(e) => chooseLesson(e.target.value)}
          >
            <option value="">Chọn bài</option>
            {items.map((item) => (
              <option key={item.id} value={item.id}>
                {item.topic ? `${item.topic}: ${item.lesson_title}` : item.lesson_title}
              </option>
            ))}
          </Select>
        </div>
      </div>
      {chosen && chosen.item.curriculum_id !== curriculumId && (
        <p className="text-sm text-fg-muted">
          Vẫn đang dùng bài “{chosen.item.lesson_title}” cho tới khi bạn chọn bài khác.
        </p>
      )}
      {error && <Alert variant="warning" title="Chưa tải được chương trình">{error}</Alert>}
      {itemId && (missing || lostItemId === itemId) && (
        <Alert variant="warning" title="Không còn dùng được bài đã chọn trong chương trình">
          Chương trình có thể đã bị xóa, sửa hoặc thôi chia sẻ. Thông tin đã điền vẫn giữ nguyên và
          vẫn lưu được.{" "}
          <button type="button" className="underline" onClick={unlink}>
            Bỏ liên kết với bài đó
          </button>
        </Alert>
      )}
      {keptOldPages && (
        <p role="status" className="text-sm text-fg-muted">
          Bài này không có trang nguồn hợp với tài liệu, nên vẫn giữ trang {pages.pageStart} đến{" "}
          {pages.pageEnd}. Bạn kiểm tra lại khoảng trang.
        </p>
      )}
      {toReplace.length > 0 && (
        <Alert variant="warning" title="Một số ô đang khác với bài vừa chọn">
          <p>{toReplace.join(", ")}: thay bằng nội dung của bài trong chương trình không?</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button type="button" size="sm" variant="secondary" onClick={() => setLastFill(null)}>
              Giữ nội dung của tôi
            </Button>
            <Button type="button" size="sm" variant="secondary" onClick={replaceMine}>
              Thay bằng chương trình
            </Button>
          </div>
        </Alert>
      )}
    </div>
  );
}
