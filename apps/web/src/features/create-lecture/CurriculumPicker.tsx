"use client";

/** Ô chọn chương trình và bài ở bước Chuẩn bị. Chọn xong điền sẵn, các ô vẫn sửa được. */
import Link from "next/link";
import React, { useEffect, useState } from "react";
import type { Material } from "@lecture/design-system";
import { Alert, Button, FieldLabel, Select } from "@/ui";
import { planFill, type FillPlan } from "./curriculum-fill";
import type { LessonValues } from "./lesson-values";
import type { PageSelection } from "./page-range";
import { useCurricula } from "./use-curricula";

export function CurriculumPicker({
  values,
  onChange,
  material,
  pages,
  onPagesChange,
  onPageLabelChange,
}: {
  values: LessonValues;
  onChange: (values: LessonValues) => void;
  material: Material | null;
  pages: PageSelection;
  onPagesChange: (pages: PageSelection) => void;
  /** Trang nguồn của bài đang chọn, để gợi ý khi đổi tài liệu. */
  onPageLabelChange: (pageLabel: string | null) => void;
}) {
  const itemId = values.curriculumItemId;
  const { curricula, details, chosen, missing, error, openCurriculum } = useCurricula(itemId);
  const [pickedId, setPickedId] = useState<string | null>(null);
  /** Các ô chờ giáo viên quyết định có thay không. */
  const [asking, setAsking] = useState<{ itemId: string; plan: FillPlan } | null>(null);
  const curriculumId = pickedId ?? chosen?.item.curriculum_id ?? "";
  const items = details[curriculumId]?.items.filter((item) => item.lesson_title.trim()) ?? [];
  const pageLabel = chosen?.item.page_label ?? null;

  useEffect(() => onPageLabelChange(pageLabel), [pageLabel, onPageLabelChange]);

  const unlink = () => {
    setAsking(null);
    onChange({ ...values, curriculumItemId: null });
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
    onChange({ ...values, ...plan.values, curriculumItemId: id });
    if (plan.pages) onPagesChange(plan.pages);
    setAsking(plan.conflicts.labels.length ? { itemId: id, plan } : null);
  };

  const replaceMine = () => {
    if (!asking) return;
    const { conflicts } = asking.plan;
    onChange({ ...values, ...conflicts.values });
    if (conflicts.pages) onPagesChange(conflicts.pages);
    setAsking(null);
  };

  if (curricula?.length === 0 && !itemId) {
    return (
      <p className="text-sm text-fg-muted">
        Chưa có chương trình nào được duyệt. Bạn cứ nhập tay, hoặc{" "}
        <Link href="/curricula" className="underline">
          nạp chương trình dạy
        </Link>{" "}
        để lần sau chọn bài.
      </p>
    );
  }

  return (
    <div className="space-y-3">
      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <FieldLabel htmlFor="curriculum" hint="Không bắt buộc">
            Chương trình dạy
          </FieldLabel>
          <Select
            id="curriculum"
            value={curriculumId}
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
            disabled={!curriculumId}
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
      {missing && (
        <Alert variant="warning" title="Không còn thấy bài đã chọn trong chương trình">
          Thông tin đã điền vẫn giữ nguyên.{" "}
          <button type="button" className="underline" onClick={unlink}>
            Bỏ liên kết với bài đó
          </button>
        </Alert>
      )}
      {asking && asking.itemId === itemId && (
        <Alert variant="warning" title="Bạn đã tự sửa một số ô">
          <p>
            {asking.plan.conflicts.labels.join(", ")}: thay bằng nội dung của bài trong chương trình
            không?
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button type="button" size="sm" variant="secondary" onClick={() => setAsking(null)}>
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
